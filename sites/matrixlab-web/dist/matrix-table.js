const ROW_PAGE = 12;
const COLUMN_PAGE = 8;
const MAGNITUDE = '(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:e[+-]?\\d+)?';
const realNumber = new RegExp(`^[+-]?${MAGNITUDE}$`, 'i');
const complexNumber = new RegExp(`^([+-]?${MAGNITUDE})([+-]${MAGNITUDE})j$`, 'i');

function displayValue(value, digits) {
  const rounded = number => String(Number(Number(number).toPrecision(digits)));
  if (realNumber.test(value)) return rounded(value);
  const unwrapped = value.replace(/^\(|\)$/g, '');
  if (unwrapped.endsWith('j') && realNumber.test(unwrapped.slice(0, -1))) {
    return `${rounded(unwrapped.slice(0, -1))}j`;
  }
  const match = unwrapped.match(complexNumber);
  if (!match) return value;
  const [, real, imaginary] = match;
  const imagText = rounded(imaginary);
  return `${rounded(real)}${imagText.startsWith('-') ? '' : '+'}${imagText}j`;
}

export function matrixTable(matrix, digits = 7) {
  const rows = matrix.source.trim().split(/\r?\n/).filter(row => row.trim());
  const columns = rows[0]?.trim().split(/\s+/).length ?? 0;
  const precision = [4, 7, 10, 12].includes(digits) ? digits : 7;
  const container = document.createElement('div');
  container.className = 'matrix-table-view';

  const scroll = document.createElement('div');
  scroll.className = 'matrix-table-scroll';
  scroll.tabIndex = 0;
  scroll.setAttribute('role', 'region');
  scroll.setAttribute('aria-label', `Bảng ô ${matrix.name}`);

  const table = document.createElement('table');
  table.className = 'matrix-table';
  table.setAttribute('aria-label', matrix.name);
  const head = table.createTHead();
  const body = table.createTBody();
  scroll.append(table);

  const summary = document.createElement('p');
  summary.className = 'field-hint matrix-table-summary';
  summary.setAttribute('aria-live', 'polite');
  const panel = document.createElement('div');
  panel.className = 'matrix-table-panel';
  const frame = document.createElement('div');
  frame.className = 'matrix-table-frame';
  frame.append(scroll);
  panel.append(frame);
  container.append(summary, panel);

  let rowStart = 0;
  let colStart = 0;
  const controls = [];
  function addPaging(label, move, disabled) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'button outline small';
    button.textContent = label;
    button.addEventListener('click', () => {
      move();
      render();
      scroll.scrollLeft = 0;
    });
    controls.push({button, disabled});
  }
  if (rows.length > ROW_PAGE) {
    addPaging('Hàng trước', () => { rowStart -= ROW_PAGE; }, () => rowStart === 0);
    addPaging('Hàng sau', () => { rowStart += ROW_PAGE; }, () => rowStart + ROW_PAGE >= rows.length);
  }
  if (columns > COLUMN_PAGE) {
    addPaging('Cột trước', () => { colStart -= COLUMN_PAGE; }, () => colStart === 0);
    addPaging('Cột sau', () => { colStart += COLUMN_PAGE; }, () => colStart + COLUMN_PAGE >= columns);
  }
  if (controls.length) {
    const paging = document.createElement('div');
    paging.className = 'matrix-table-paging';
    paging.append(...controls.map(({button}) => button));
    container.append(paging);
  }

  function addHeader(row, text, scope) {
    const header = document.createElement('th');
    header.scope = scope;
    header.textContent = text;
    row.append(header);
  }
  function render() {
    head.replaceChildren();
    body.replaceChildren();
    const rowEnd = Math.min(rows.length, rowStart + ROW_PAGE);
    const colEnd = Math.min(columns, colStart + COLUMN_PAGE);
    const header = head.insertRow();
    header.insertCell();
    for (let col = colStart; col < colEnd; col++) addHeader(header, col + 1, 'col');
    for (let index = rowStart; index < rowEnd; index++) {
      const row = body.insertRow();
      addHeader(row, index + 1, 'row');
      const values = rows[index].trim().split(/\s+/);
      for (const value of values.slice(colStart, colEnd)) {
        const cell = row.insertCell();
        const number = document.createElement('span');
        number.textContent = displayValue(value, precision);
        number.title = value;
        cell.append(number);
      }
    }
    summary.textContent = `${rows.length} hàng × ${columns} cột`;
    if (controls.length) {
      summary.textContent += ` · Hàng ${rowStart + 1}–${rowEnd}, cột ${colStart + 1}–${colEnd}`;
    }
    for (const {button, disabled} of controls) button.disabled = disabled();
  }
  render();
  return container;
}
