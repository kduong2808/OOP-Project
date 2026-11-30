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

export async function readMatrixImage(file) {
  const bitmap = await createImageBitmap(file).catch(() => {
    throw new Error('Không mở được ảnh. Hãy chọn tệp PNG, JPG hoặc WebP.');
  });
  const canvas = document.createElement('canvas');
  try {
    const longestSide = Math.max(bitmap.width, bitmap.height);
    const scale = Math.min(3000 / longestSide, Math.max(1, 1400 / longestSide));
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext('2d');
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  } finally {
    bitmap.close();
  }
  const tesseract = await loadEngine();
  const worker = await tesseract.createWorker('eng', 1, {workerPath: TESSERACT + 'worker.min.js'});
  try {
    await worker.setParameters({tessedit_pageseg_mode: tesseract.PSM.SINGLE_BLOCK, preserve_interword_spaces: '1'});
    const {data} = await worker.recognize(canvas);
    return normalizeMatrixText(data.text);
  } finally {
    await worker.terminate();
  }
}
