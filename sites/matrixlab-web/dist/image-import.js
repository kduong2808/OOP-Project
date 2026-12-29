import { components, digitImage, digitParts, DIGITS, inkMask, matrixCells, skew } from './matrix-layout.js?v=ocr-2';

const TESSERACT = 'https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/';
let engine;

function loadEngine() {
  engine ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = TESSERACT + 'tesseract.min.js';
    script.onload = () => resolve(window.Tesseract);
    script.onerror = () => {
      engine = undefined;
      script.remove();
      reject(new Error('Không tải được bộ nhận dạng ảnh. Hãy kiểm tra kết nối Internet.'));
    };
    document.head.append(script);
  });
  return engine;
}

export function normalizeMatrixText(text) {
  return text.normalize('NFKC')
    .replace(/[−–—]/g, '-')
    .replace(/[\[\]⎡⎢⎣⎤⎥⎦│|]/g, ' ')
    .replace(/(^|\s)\((?=\s|[-+\d.])/gm, '$1')
    .replace(/\)(?=\s|$)/gm, ' ')
    .split(/\r?\n/)
    .map(line => line.trim().replace(/[ \t]+/g, ' '))
    .filter(Boolean)
    .join('\n');
}

function draw(bitmap, angle = 0) {
  const longestSide = Math.max(bitmap.width, bitmap.height);
  const scale = Math.min(2000 / longestSide, Math.max(1, 1400 / longestSide));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
  canvas.height = Math.max(1, Math.round(bitmap.height * scale));
  const context = canvas.getContext('2d', {willReadFrequently: true});
  context.fillStyle = '#fff';
  context.fillRect(0, 0, canvas.width, canvas.height);
  if (angle) {
    context.translate(canvas.width / 2, canvas.height / 2);
    context.rotate(-angle);
    context.translate(-canvas.width / 2, -canvas.height / 2);
  }
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return canvas;
}

function analyse(canvas) {
  const mask = inkMask(canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height));
  return {...components(mask), width: canvas.width};
}

/** Two readings of the same digits must agree; otherwise '?' asks the user to look at the picture. */
async function recognizeDigits(worker, mark, picture) {
  const read = async (part, copies) => (await worker.recognize(digitImage(part, picture, copies))).data.text.replace(/\D/g, '');
  const single = async part => {
    // Only a 1 is this narrow.
    if (part.right - part.left < .42 * (part.parts[0].bottom - part.parts[0].top)) return '1';
    const text = await read(part, 3), size = text.length / 3;
    return Number.isInteger(size) && size && text === text.slice(0, size).repeat(3) ? text.slice(0, size) : '';
  };
  const whole = await read(mark, 1);
  let apart = '';
  for (const digit of mark.digits) apart += await single(digit) || '?';
  if (!apart.includes('?')) return !whole || whole === apart || whole.length !== apart.length ? apart
    : [...apart].map((digit, i) => digit === whole[i] ? digit : '?').join('');
  return whole.length === mark.digits.length ? whole : apart;
}

async function recognizeCells(worker, tesseract, rows, picture) {
  await worker.setParameters({tessedit_pageseg_mode: tesseract.PSM.SINGLE_WORD, tessedit_char_whitelist: DIGITS});
  const lines = [];
  for (const row of rows) {
    const cells = [];
    for (const cell of row) {
      let text = '';
      for (const mark of cell) {
        text += mark.kind === 'digit' ? await recognizeDigits(worker, mark, picture) : mark.kind;
      }
      cells.push(text);
    }
    lines.push(cells.join(' '));
  }
  return lines.join('\n');
}

export async function readMatrixImage(file) {
  const bitmap = await createImageBitmap(file).catch(() => {
    throw new Error('Không mở được ảnh. Hãy chọn tệp PNG, JPG hoặc WebP.');
  });
  let canvas, picture;
  try {
    canvas = draw(bitmap);
    picture = analyse(canvas);
    const {digits, unit} = digitParts(picture.parts);
    const angle = skew(digits, unit);
    if (Math.abs(angle) > .006) {
      canvas = draw(bitmap, angle);
      picture = analyse(canvas);
    }
    if (matrixCells(picture).complex) canvas = draw(bitmap);
  } finally {
    bitmap.close();
  }
  const {rows, complex} = matrixCells(picture);
  const tesseract = await loadEngine();
  const worker = await tesseract.createWorker('eng', 1, {workerPath: TESSERACT + 'worker.min.js'});
  try {
    if (rows.length && !complex) return await recognizeCells(worker, tesseract, rows, picture);
    // Complex numbers and unusual layouts: read the whole picture as one block of text.
    await worker.setParameters({tessedit_pageseg_mode: tesseract.PSM.SINGLE_BLOCK, preserve_interword_spaces: '1'});
    const {data} = await worker.recognize(canvas);
    return normalizeMatrixText(data.text);
  } finally {
    await worker.terminate();
  }
}
