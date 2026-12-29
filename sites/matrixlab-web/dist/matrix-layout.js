// Find the numbers of a matrix in a picture: clean background, drop frames and brackets, split rows and cells.
const DIGITS = '0123456789';

function grayscale({data, width, height}) {
  const gray = new Float32Array(width * height);
  for (let i = 0; i < gray.length; i++) gray[i] = .299 * data[4*i] + .587 * data[4*i+1] + .114 * data[4*i+2];
  return gray;
}

function boxMean(values, width, height, radius) {
  const sums = new Float64Array((width + 1) * (height + 1));
  for (let y = 0; y < height; y++) {
    let line = 0;
    for (let x = 0; x < width; x++) {
      line += values[y*width + x];
      sums[(y+1)*(width+1) + x+1] = sums[y*(width+1) + x+1] + line;
    }
  }
  const mean = new Float32Array(values.length);
  for (let y = 0; y < height; y++) {
    const top = Math.max(0, y - radius), bottom = Math.min(height, y + radius + 1);
    for (let x = 0; x < width; x++) {
      const left = Math.max(0, x - radius), right = Math.min(width, x + radius + 1);
      mean[y*width + x] = (sums[bottom*(width+1) + right] - sums[top*(width+1) + right]
        - sums[bottom*(width+1) + left] + sums[top*(width+1) + left]) / ((bottom - top) * (right - left));
    }
  }
  return mean;
}

/** 1 where the picture has ink. Works on light, dark and unevenly lit backgrounds. */
export function inkMask(image) {
  const {width, height} = image;
  let gray = grayscale(image);
  const sorted = gray.filter((_, i) => i % 97 === 0).sort();
  if (sorted[sorted.length >> 1] < 110) gray = gray.map(value => 255 - value);
  gray = boxMean(gray, width, height, 1);
  const mean = boxMean(gray, width, height, Math.max(12, Math.round(Math.max(width, height) / 16)));
  const ink = new Uint8Array(gray.length);
  for (let i = 0; i < ink.length; i++) ink[i] = gray[i] < mean[i] * .82 ? 1 : 0;
  return {ink, width, height};
}

/** Connected groups of ink with their bounding boxes; labels[i] is the 1-based group of pixel i. */
export function components({ink, width, height}) {
  const labels = new Int32Array(ink.length), stack = new Int32Array(ink.length), found = [];
  for (let start = 0; start < ink.length; start++) {
    if (!ink[start] || labels[start]) continue;
    const part = {id: found.length + 1, left: width, right: 0, top: height, bottom: 0, area: 0};
    let size = 0;
    stack[size++] = start;
    labels[start] = part.id;
    while (size) {
      const at = stack[--size], x = at % width, y = (at - x) / width;
      part.area++;
      part.left = Math.min(part.left, x); part.right = Math.max(part.right, x + 1);
      part.top = Math.min(part.top, y); part.bottom = Math.max(part.bottom, y + 1);
      for (let j = Math.max(0, y-1); j <= Math.min(height-1, y+1); j++)
        for (let i = Math.max(0, x-1); i <= Math.min(width-1, x+1); i++) {
          const next = j*width + i;
          if (ink[next] && !labels[next]) { labels[next] = part.id; stack[size++] = next; }
        }
    }
    part.width = part.right - part.left; part.height = part.bottom - part.top;
    part.x = (part.left + part.right) / 2; part.y = (part.top + part.bottom) / 2;
    found.push(part);
  }
  return {labels, parts: found};
}

const median = values => values.sort((a, b) => a - b)[values.length >> 1];
const solid = part => part.area / (part.width * part.height) > .17;

/** Digit-sized groups and the digit height. Frames, brackets and specks are left out. */
export function digitParts(parts) {
  let tall = parts.filter(p => p.height >= 14 && p.height > 1.05 * p.width && p.height < 9 * p.width && solid(p));
  if (!tall.length) return {digits: [], unit: 0};
  // Text is what repeats at one height: take the height shared by most groups, slightly preferring large ones.
  let unit = 0, best = -1;
  for (const p of tall) {
    const score = tall.reduce((sum, q) => sum + (Math.abs(q.height - p.height) <= .15 * p.height ? 1 : 0), 0) * p.height ** .25;
    if (score > best) { best = score; unit = p.height; }
  }
  unit = median(tall.filter(p => Math.abs(p.height - unit) <= .15 * unit).map(p => p.height));
  // Some fonts draw 0, 1 and 2 at about two thirds of the height of the other digits.
  const digits = parts.filter(p => p.height > .6 * unit && p.height < 1.35 * unit && p.width < 6 * unit && solid(p));
  return {digits, unit};
}

/** Skew in radians, found by making the rows of digits as sharp as possible. */
export function skew(digits, unit) {
  if (digits.length < 4) return 0;
  let best = 0, score = -1;
  for (let step = -24; step <= 24; step++) {
    const angle = step * Math.PI / 720, rows = new Map();
    for (const p of digits) {
      const position = (p.y * Math.cos(angle) - p.x * Math.sin(angle)) / (unit * .2);
      const low = Math.floor(position), part = position - low;
      rows.set(low, (rows.get(low) ?? 0) + 1 - part);
      rows.set(low + 1, (rows.get(low + 1) ?? 0) + part);
    }
    const value = [...rows.values()].reduce((sum, v) => sum + v * v, 0) - Math.abs(step) * 1e-3;
    if (value > score) { score = value; best = angle; }
  }
  return best;
}

function splitThreshold(rows, unit) {
  const gaps = rows.flatMap(row => row.slice(1).map((mark, i) => mark.left - row[i].right)).sort((a, b) => a - b);
  let limit = .55 * unit, jump = 0;
  for (let i = 1; i < gaps.length; i++) {
    if (gaps[i-1] < .75 * unit && gaps[i] > .4 * unit && gaps[i] - gaps[i-1] > jump) {
      jump = gaps[i] - gaps[i-1];
      limit = (gaps[i] + gaps[i-1]) / 2;
    }
  }
  return limit;
}

/** Columns taken by a minus sign that touches the digit on its right, or 0. */
function joinedMinus(part, {labels, width}, unit) {
  let end = 0;
  for (let x = part.left; x < part.right; x++) {
    let top = -1, bottom = -1;
    for (let y = part.top; y < part.bottom; y++) if (labels[y*width + x] === part.id) { if (top < 0) top = y; bottom = y + 1; }
    const middle = ((top + bottom) / 2 - part.top) / part.height;
    if (bottom - top > .24 * unit || middle < .3 || middle > .8) break;
    end = x + 1 - part.left;
  }
  return end > .2 * unit ? end : 0;
}

/** Rows of cells; a cell is a list of marks: '-', '.', or a run of digits still to be recognised. */
export function matrixCells(picture) {
  const {parts} = picture;
  const {digits, unit} = digitParts(parts);
  if (!digits.length) return {rows: [], unit, complex: false};
  const lines = [];
  for (const p of [...digits].sort((a, b) => a.y - b.y)) {
    const line = lines.at(-1);
    if (line && p.y - line.y < .5 * unit) {
      line.items.push(p);
      line.y = line.items.reduce((sum, q) => sum + q.y, 0) / line.items.length;
    } else lines.push({y: p.y, items: [p]});
  }
  const used = new Set(digits.map(p => p.id));
  const small = parts.filter(p => !used.has(p.id) && p.height < .75 * unit && p.width < .95 * unit
    && Math.max(p.width, p.height) > .08 * unit && p.area > .004 * unit * unit);
  let complex = false;
  const rows = lines.map(({y, items}) => {
    const marks = items.flatMap(p => {
      const cut = joinedMinus(p, picture, unit);
      const digit = {kind: 'digit', left: p.left + cut, right: p.right, ids: [p.id], part: {...p, left: p.left + cut}};
      return cut ? [{kind: '-', left: p.left, right: p.left + cut, ids: []}, digit] : [digit];
    });
    for (const p of small) {
      const offset = (p.y - y) / unit;
      if (Math.abs(offset) > .75) continue;
      const host = marks.find(m => m.kind === 'digit' && Math.min(m.right, p.right) - Math.max(m.left, p.left) > .5 * p.width);
      if (host) { host.ids.push(p.id); continue; }
      if (Math.abs(offset) < .3 && p.width > .16 * unit && p.width > 1.3 * p.height && p.height < .3 * unit) marks.push({kind: '-', left: p.left, right: p.right, ids: []});
      else if (offset > .15 && p.width < .35 * unit && p.height < .45 * unit) marks.push({kind: '.', left: p.left, right: p.right, ids: []});
      else if (Math.abs(offset) < .3 && p.height > .3 * unit && p.width > .3 * unit
        && items.some(q => q.right <= p.left && p.left - q.right < .7 * unit) && items.some(q => q.left >= p.right && q.left - p.right < .7 * unit)) complex = true;
    }
    return marks.sort((a, b) => a.left - b.left);
  });
  const limit = splitThreshold(rows, unit);
  const cellRows = rows.map(row => {
    const cells = [];
    row.forEach((mark, i) => {
      const gap = i ? mark.left - row[i-1].right : Infinity;
      if (gap > limit || mark.kind === '-') cells.push([]);
      const cell = cells.at(-1);
      if (mark.kind === 'digit' && cell.at(-1)?.kind === 'digit') {
        cell.at(-1).ids.push(...mark.ids);
        cell.at(-1).right = mark.right;
        cell.at(-1).parts.push(mark.part);
        cell.at(-1).digits.push({...mark, parts: [mark.part]});
      } else cell.push({...mark, parts: mark.part ? [mark.part] : [], digits: [{...mark, parts: [mark.part]}]});
    });
    // A minus or a dot without digits is a scratch, not a number.
    return cells.filter(cell => cell.some(mark => mark.kind === 'digit'))
      .map(cell => cell.filter((mark, i) => mark.kind !== '.' || (i > 0 && i < cell.length - 1)));
  });
  // A matrix is rectangular: a much shorter first or last row is an edge of the photo.
  const usual = median(cellRows.map(row => row.length));
  while (cellRows.length && cellRows[0].length < usual / 2) cellRows.shift();
  while (cellRows.length && cellRows.at(-1).length < usual / 2) cellRows.pop();
  return {unit, complex, rows: cellRows};
}

/** Black digits on white, all at the same height, ready for the recogniser. */
export function digitImage(mark, {labels, width}, copies = 1) {
  const top = Math.min(...mark.parts.map(p => p.top)), bottom = Math.max(...mark.parts.map(p => p.bottom));
  const w = mark.right - mark.left, h = bottom - top, ids = new Set(mark.ids);
  const raw = document.createElement('canvas');
  raw.width = w; raw.height = h;
  const image = new ImageData(w, h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const at = 4 * (y*w + x), value = ids.has(labels[(y + top)*width + x + mark.left]) ? 0 : 255;
    image.data[at] = image.data[at+1] = image.data[at+2] = value;
    image.data[at+3] = 255;
  }
  raw.getContext('2d').putImageData(image, 0, 0);
  const scale = 44 / h, pad = 22, step = Math.round(w * scale) + 10, canvas = document.createElement('canvas');
  canvas.width = step * copies - 10 + 2 * pad; canvas.height = 44 + 2 * pad;
  const context = canvas.getContext('2d');
  context.fillStyle = '#fff';
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = 'high';
  for (let i = 0; i < copies; i++) context.drawImage(raw, pad + i * step, pad, step - 10, 44);
  return canvas;
}

export {DIGITS};
