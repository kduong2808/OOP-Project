const COO_MARKER = '# MatrixLab COO';
const MAX_DENSE_SIDE = 900;
const MAX_CELLS = 400_000;

export function textMatrixRecord(text, name) {
  const source = text.trim();
  const coo = /^# MatrixLab COO(?:\r?\n|$)/.exec(source);
  return {name, source: coo ? source.slice(coo[0].length) : source, sparse: Boolean(coo)};
}

const elements = (xml, name) => Array.from(xml.getElementsByTagNameNS('*', name));
const textParts = element => elements(element, 't')
  .filter(part => part.parentNode.localName !== 'rPh').map(part => part.textContent).join('');

async function readXml(zip, path, optional = false) {
  const entry = zip.file(path);
  if (!entry && optional) return null;
  if (!entry) throw new Error('Cấu trúc tệp Excel không hợp lệ.');
  const source = await entry.async('string');
  if (/<!DOCTYPE/i.test(source)) throw new Error('Tệp Excel chứa khai báo XML không được hỗ trợ.');
  const xml = new DOMParser().parseFromString(source, 'application/xml');
  if (elements(xml, 'parsererror').length) throw new Error('Không đọc được nội dung XML của tệp Excel.');
  return xml;
}

function cellPosition(address) {
  const match = /^([A-Z]{1,3})([1-9]\d{0,6})$/.exec(address);
  if (!match) throw new Error('Tọa độ ô trong tệp Excel không hợp lệ.');
  const column = [...match[1]].reduce((value, letter) => value * 26 + letter.charCodeAt(0) - 64, 0);
  const row = Number(match[2]);
  if (column > 16384 || row > 1048576) throw new Error('Tọa độ ô trong tệp Excel không hợp lệ.');
  return [row, column];
}

function sheetRecord(xml, shared, sheet, name) {
  const cells = new Map();
  let firstRow = Infinity, firstCol = Infinity, lastRow = 0, lastCol = 0;
  for (const cell of elements(xml, 'c')) {
    const raw = elements(cell, 'v')[0]?.textContent;
    const type = cell.getAttribute('t');
    const address = cell.getAttribute('r');
    const value = type === 'inlineStr' ? textParts(cell) : type === 's' ? shared[Number(raw)] : raw;
    if ((elements(cell, 'f').length && value == null) ||
        ((value != null || type === 'e') && type && !['n', 's', 'str', 'inlineStr'].includes(type))) {
      throw new Error(`Sheet ${sheet}, ô ${address} cần có giá trị số.`);
    }
    const token = String(value ?? '').trim();
    if (!token) continue;
    const [row, col] = cellPosition(address);
    cells.set(`${row},${col}`, token);
    if (cells.size > MAX_CELLS) throw new Error(`Sheet ${sheet} vượt giới hạn kích thước ma trận.`);
    firstRow = Math.min(firstRow, row);
    firstCol = Math.min(firstCol, col);
    lastRow = Math.max(lastRow, row);
    lastCol = Math.max(lastCol, col);
  }
  if (!cells.size) throw new Error(`Sheet ${sheet} không có dữ liệu.`);
  const height = lastRow - firstRow + 1;
  const width = lastCol - firstCol + 1;
  const sparse = cells.get(`${firstRow},${firstCol}`) === COO_MARKER;
  if (height * width > MAX_CELLS ||
      (sparse ? width > 3 : height > MAX_DENSE_SIDE || width > MAX_DENSE_SIDE)) {
    throw new Error(`Sheet ${sheet} vượt giới hạn kích thước ma trận.`);
  }
  const rows = [];
  for (let row = firstRow + Number(sparse); row <= lastRow; row++) {
    const values = [];
    for (let col = firstCol; col <= lastCol; col++) {
      const token = cells.get(`${row},${col}`) ?? '';
      if (/[\s,]/.test(token)) throw new Error(`Sheet ${sheet}, dòng ${row} có ô chứa nhiều giá trị.`);
      values.push(sparse ? token : token || '0');
    }
    if (sparse) {
      while (values.at(-1) === '') values.pop();
      if (values.includes('')) throw new Error(`Sheet ${sheet}, dòng ${row} có ô COO trống.`);
    }
    rows.push(values.join(' '));
  }
  return {name, source: rows.join('\n'), sparse};
}

function workbookPath(target) {
  const base = new URL(target, 'https://xlsx.invalid/xl/workbook.xml');
  if (base.origin !== 'https://xlsx.invalid' || !base.pathname.startsWith('/xl/')) {
    throw new Error('Đường dẫn sheet Excel không hợp lệ.');
  }
  return decodeURIComponent(base.pathname.slice(1));
}

export async function readWorkbookMatrices(file, target) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes[0] !== 0x50 || bytes[1] !== 0x4b) throw new Error('Tệp Excel cần được lưu ở định dạng .xlsx.');
  const zip = await globalThis.JSZip.loadAsync(bytes);
  const [workbook, relationships, sharedStrings] = await Promise.all([
    readXml(zip, 'xl/workbook.xml'), readXml(zip, 'xl/_rels/workbook.xml.rels'), readXml(zip, 'xl/sharedStrings.xml', true)
  ]);
  const targets = new Map(elements(relationships, 'Relationship')
    .filter(rel => rel.getAttribute('Type')?.endsWith('/worksheet') && rel.getAttribute('TargetMode') !== 'External')
    .map(rel => [rel.getAttribute('Id'), rel.getAttribute('Target')]));
  const sheets = elements(workbook, 'sheet').map(sheet => {
    const id = [...sheet.attributes].find(attribute => attribute.localName === 'id')?.value;
    return {name: sheet.getAttribute('name'), path: targets.get(id)};
  }).filter(sheet => sheet.path);
  const find = name => sheets.find(sheet => sheet.name.trim().toUpperCase() === name);
  const b = find('B');
  const a = find('A') ?? sheets.find(sheet => sheet !== b) ?? b;
  if (!a) throw new Error('Tệp Excel không có sheet ma trận.');
  const selected = target ? [[target, find(target) ?? a]] : [['A', a]];
  if (!target && b && b !== a) selected.push(['B', b]);
  const shared = sharedStrings ? elements(sharedStrings, 'si').map(textParts) : [];
  return Promise.all(selected.map(async ([name, sheet]) =>
    sheetRecord(await readXml(zip, workbookPath(sheet.path)), shared, sheet.name, name)));
}

const spreadsheetNS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const relationshipNS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const packageNS = 'http://schemas.openxmlformats.org/package/2006/relationships';
const escapeXml = value => value.replace(/[<>&"]/g, char => ({'<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;'}[char]));

function columnName(index) {
  let column = '';
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    column = String.fromCharCode(65 + (n - 1) % 26) + column;
  }
  return column;
}

export async function writeMatrixWorkbook(matrix, sheetName = 'A') {
  const rows = matrix.source.trim().split(/\r?\n/).map(row => row.trim().split(/\s+/));
  if (matrix.sparse) rows.unshift([COO_MARKER]);
  const width = matrix.sparse ? 3 : rows[0].length;
  if (rows.length * width > MAX_CELLS ||
      (!matrix.sparse && (rows.length > MAX_DENSE_SIDE || width > MAX_DENSE_SIDE))) {
    throw new Error('Ma trận quá lớn để xuất Excel. Hãy chọn TXT, MTX hoặc NPZ.');
  }
  const data = rows.map((row, i) => `<row r="${i + 1}">${row.map((value, j) => {
    const ref = columnName(j) + (i + 1);
    const numeric = Number(value);
    return Number.isFinite(numeric) && (!Number.isInteger(numeric) || Number.isSafeInteger(numeric))
      ? `<c r="${ref}"><v>${numeric}</v></c>`
      : `<c r="${ref}" t="inlineStr"><is><t>${escapeXml(value)}</t></is></c>`;
  }).join('')}</row>`).join('');
  const zip = new globalThis.JSZip();
  zip.file('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>');
  zip.file('_rels/.rels', `<Relationships xmlns="${packageNS}"><Relationship Id="rId1" Type="${relationshipNS}/officeDocument" Target="xl/workbook.xml"/></Relationships>`);
  zip.file('xl/_rels/workbook.xml.rels', `<Relationships xmlns="${packageNS}"><Relationship Id="rId1" Type="${relationshipNS}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`);
  zip.file('xl/workbook.xml', `<workbook xmlns="${spreadsheetNS}" xmlns:r="${relationshipNS}"><sheets><sheet name="${escapeXml(sheetName)}" sheetId="1" r:id="rId1"/></sheets></workbook>`);
  zip.file('xl/worksheets/sheet1.xml', `<worksheet xmlns="${spreadsheetNS}"><sheetData>${data}</sheetData></worksheet>`);
  return zip.generateAsync({type: 'uint8array', compression: 'DEFLATE'});
}
