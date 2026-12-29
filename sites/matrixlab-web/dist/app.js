import { MatrixEditor } from './editor.js?v=enter-navigation';
import { matrixTable } from './matrix-table.js';
import { setupAccount } from './account.js';
import { setupCustomSolver } from './custom-solver.js?v=custom-solver';
import { readWorkbookMatrices, textMatrixRecord, writeMatrixWorkbook } from './workbook-import.js?v=matrix-files';
import { downloadFile } from './file-download.js';
import { transformPlot, latexReport } from './matrix-tools.js';
import { readMatrixImage } from './image-import.js?v=ocr-2';

const $ = id => document.getElementById(id);
const icons = {
  grid: 'M3.4 3.5 9.7 3.1l.3 6.6-6.7.4z M14.1 3.3l6.4.2.3 6.3-6.8.1z M3.3 14.2l6.6-.2-.1 6.6-6.5.3z M14 14.3l6.8-.2-.2 6.6-6.4.1z',
  layers: 'M2.3 8.1 12 3.3l9.7 4.5-9.6 5.2z M2.5 12.3l9.4 5.1 9.7-5.3 M2.7 16.6l9.3 4.7 9.4-4.9',
  clock: 'M12.1 3c5.4-.2 9 3.6 9 8.9.1 4.9-3.8 9.3-9 9.3-5.4.1-9.3-3.9-9.3-9.1.1-5.1 4.1-9 9.3-9.1Z M11.8 7.8l.2 4.6 3.3 2.2',
  experiment: 'M8.2 3.4h7.5 M9.4 3.4v6.3L4 18.4q-1.2 2.1 1.7 2.4h12.7q2.8-.2 1.7-2.3l-5.8-8.8.2-6.3 M6.6 15.1q2.9-1.4 5.5-.1t5.3-.2',
  folder: 'M3 7V5h6l2 2h10v13H3z',
  save: 'M4 3h13l4 4v14H3V3z M7 3v7h10V3 M7 21v-7h10v7',
  upload: 'M12 16V3 M7 8l5-5 5 5 M4 16v5h16v-5',
  download: 'M12 3v13 M7 11l5 5 5-5 M4 18v3h16v-3',
  clipboard: 'M9 4H5v17h14V4h-4 M9 2h6v4H9z',
  shuffle: 'M3 6h3c6 0 6 12 12 12h3 M17 3l4 3-4 3 M3 18h3c6 0 6-12 12-12h3 M17 15l4 3-4 3',
  erase: 'm15 3 7 7-12 12H6l-5-5z M8 10l7 7 M10 22h12',
  plus: 'M12 5v14 M5 12h14',
  check: 'm5 12 4 4L20 5',
  lock: 'M5 10h14v11H5z M8 10V6a4 4 0 0 1 8 0v4 M12 14v3',
  bulb: 'M9 18h6 M9 21h6 M8 14a7 7 0 1 1 8 0l-1 4H9z',
  book: 'M12.2 5.6 12 20.4 M3.2 4.1q5.3-1.2 9 1.5 4.2-2.8 8.6-1.5l.1 14.3q-5.3-.7-8.9 2-3.6-2.3-8.8-1.7z',
  image: 'M4 5h16v14H4z M8.5 10.5a1.5 1.5 0 1 0 0-.1 M5 16.5l4.2-4.2 3.3 3.1 2.8-2.6L19 16.5',
  menu: 'M4 6h16 M4 12h16 M4 18h16',
  moon: 'M20.8 14a9 9 0 0 1-10.9-10.9A9 9 0 1 0 20.8 14Z',
  sun: 'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5 19 19 M5 19l1.5-1.5 M17.5 6.5 19 5',
  close: 'm6 6 12 12 M6 18 18 6'
};
const pencilIcons = new Set(['grid', 'layers', 'clock', 'book', 'experiment', 'image', 'account', 'sun', 'moon']);

function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.classList.add('icon');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', icons[name] || icons.grid);
  if (pencilIcons.has(name)) {
    svg.classList.add('pencil-icon');
    const echo = path.cloneNode();
    echo.classList.add('pencil-echo');
    svg.append(echo);
  }
  svg.append(path);
  return svg;
}
document.querySelectorAll('[data-icon]').forEach(el => el.replaceChildren(icon(el.dataset.icon)));
const groups = {
  decomposition: ['LU', 'QR', 'Cholesky', 'SVD'],
  eigen: ['Trị riêng'],
  solve: ['Giải AX = B', 'Giải hệ bằng RREF', 'Bình phương tối thiểu', 'So sánh LU / QR / CG / SD', 'Thuật toán của bạn'],
  study: ['Biến đổi sơ cấp', 'Tính chất ma trận', 'Không gian vector', 'Biến đổi 2D'],
  basic: ['A + B', 'A − B', 'A × B', 'Chuyển vị', 'Liên hợp chuyển vị', 'Thống kê', 'Nghịch đảo',
    'Giả nghịch đảo', 'RREF'
  ]
};
const labels = {
  'LU': 'Phân rã LU',
  'QR': 'Phân rã QR',
  'Cholesky': 'Phân rã Cholesky',
  'SVD': 'Phân rã SVD',
  'Trị riêng': 'Trị riêng & vector riêng',
  'Giải AX = B': 'Giải hệ AX = B',
  'Thống kê': 'Thống kê ma trận'
};
const help = {
  'LU': 'LU thưa dùng hoán vị hàng và cột để giảm số phần tử phát sinh.',
  'QR': 'A = Q·R. Với QR thưa lớn, Q có thể được lưu dưới dạng các phép xoay.',
  'Cholesky': 'A phải vuông, Hermitian và xác định dương. Với Cholesky thưa, kiểm tra thứ tự hàng/cột p.',
  'SVD': 'Nhập k > 0 để tính trực tiếp k bộ ba kỳ dị lớn nhất của ma trận thưa. k = 0 lấy toàn phổ trong giới hạn tính đặc.',
  'Trị riêng': 'A phải vuông. Nhập k > 0 để tìm k trị riêng thưa có môđun lớn nhất. k = 0 lấy toàn phổ trong giới hạn tính đặc.',
  'Giải AX = B': 'A vuông, không suy biến. B phải có cùng số hàng với A.',
  'RREF': 'Đưa A về dạng bậc thang rút gọn bằng Gauss–Jordan. Dùng ma trận đặc.',
  'Biến đổi sơ cấp': 'Chọn thao tác và số thứ tự hàng trong A, tính từ 1.',
  'Tính chất ma trận': 'Kiểm tra cấu trúc, xác định dương, hạng số và số điều kiện của A.',
  'Không gian vector': 'Tìm cơ sở không gian cột, không gian hàng và nghiệm thuần nhất của A.',
  'So sánh LU / QR / CG / SD': 'Dùng A vuông dạng đặc. CG và SD yêu cầu A Hermitian xác định dương.',
  'Thuật toán của bạn': 'Viết một bộ giải AX = B bằng Python. Web chạy nó cùng LU, QR, CG, SD và tự tính phần dư. A vuông, dạng đặc, tối đa 128 × 128.',
  'Biến đổi 2D': 'Nhập A thực 2 × 2 và vector B thực 2 × 1 để xem trước và sau biến đổi.',
  'Giải hệ bằng RREF': 'Phân loại nghiệm theo từng cột của B. Dùng ma trận đặc, A và B cùng số hàng.',
  'Bình phương tối thiểu': 'Tìm X làm nhỏ nhất ‖AX − B‖. A và B có cùng số hàng.',
  'A + B': 'Cộng từng phần tử; A và B phải cùng kích thước.',
  'A − B': 'Trừ từng phần tử; A và B phải cùng kích thước.',
  'A × B': 'Nhân ma trận: số cột A bằng số hàng B.',
  'Chuyển vị': 'Đổi hàng thành cột, giữ nguyên giá trị phức: Aᵀ.',
  'Liên hợp chuyển vị': 'Chuyển vị và liên hợp từng phần tử: Aᴴ.',
  'Thống kê': 'Chuẩn Frobenius và số phần tử khác 0. Với A thưa, hiển thị hạng cấu trúc, là cận trên của hạng số.',
  'Nghịch đảo': 'Tính A⁻¹. A phải vuông, không suy biến.',
  'Giả nghịch đảo': 'Giả nghịch đảo Moore–Penrose, kể cả khi A chữ nhật hoặc thiếu hạng.'
};
const rrefSolve = 'Giải hệ bằng RREF';
const rowEdit = 'Biến đổi sơ cấp';
const compare = 'So sánh LU / QR / CG / SD';
const custom = 'Thuật toán của bạn';
const transform = 'Biến đổi 2D';
const binary = new Set(['Giải AX = B', rrefSolve, 'Bình phương tối thiểu', 'A + B', 'A − B', 'A × B', compare, custom, transform]);
const seeds = [{
  name: 'A',
  source: '4 1 2\n1 3 0\n2 0 5',
  sparse: false
}, {
  name: 'B',
  source: '1\n2\n3',
  sparse: false
}, {
  name: 'S',
  source: '5 5\n1 1 4\n2 2 3\n3 3 2\n4 4 1\n5 5 5\n1 5 2',
  sparse: true
}];
let matrices = structuredClone(seeds),
  runs = [],
  displayed = null,
  page = 'workspace';
let worker, engineReady = false,
  engineFailed = false,
  busy = false,
  nextId = 0,
  pending = new Map(),
  currentRequest = null;
let editVersion = 0,
  autosaveTimer, toastTimer, restoreAttempted = false,
  storageFailed = false;
const STORAGE_KEY = 'matrixlab-project-v1';

function askAction(message, initial = null, label = 'Tên ma trận') {
  return new Promise(resolve => {
    const dialog = $('action-dialog');
    $('action-description').textContent = message;
    $('action-input-field').hidden = initial === null;
    $('action-input-label').textContent = label;
    const multiline = label === 'Dữ liệu ma trận';
    const field = multiline ? $('action-input') : $('action-name');
    $('action-input').hidden = !multiline;
    $('action-name').hidden = multiline;
    $('action-input-label').htmlFor = field.id;
    field.value = initial ?? '';
    $('action-title').textContent = initial === null ? 'Chờ một chút nhé' :
      'Thêm một chút thông tin';
    $('action-confirm').textContent = initial === null ? 'Tiếp tục' : 'Áp dụng';
    dialog.returnValue = '';
    dialog.addEventListener('close', () => resolve(dialog.returnValue === 'confirm' ? (
      initial === null ? true : field.value) : null), {
      once: true
    });
    dialog.showModal();
    (initial === null ? $('action-confirm') : field).focus();
  });
}
const confirmAction = message => askAction(message);
const askValue = (message, initial = '', label = 'Tên ma trận') => askAction(message, initial,
  label);
$('action-cancel').addEventListener('click', () => $('action-dialog').close('cancel'));

function toast(message) {
  $('toast').textContent = message;
  $('toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').hidden = true, 4200);
}

function showError(message, field, editor = message.startsWith('B:') ? editorB : editorA, {focus = true} = {}) {
  $('input-error').textContent = message;
  $('input-error').hidden = false;
  const match = message.match(/Ô \((\d+),\s*(\d+)\)/);
  if (!field && match && editor.mode === 'grid') {
    field = editor.cells[Number(match[1]) - 1]?.[Number(match[2]) - 1];
  }
  if (field) {
    field.setAttribute('aria-invalid', 'true');
    field.setAttribute('aria-describedby', 'input-error');
    if (focus) field.focus();
  } else if (focus) $('input-error').focus();
}

function clearError() {
  $('input-error').hidden = true;
  document.querySelectorAll('[aria-invalid=true]').forEach(el => {
    el.removeAttribute('aria-invalid');
    el.removeAttribute('aria-describedby');
  });
}

function download(data, name, type = 'application/octet-stream') {
  downloadFile(new Blob([data], {type}), name);
}

function switchPage(next) {
  page = next;
  for (const p of ['workspace', 'library', 'history']) $(`${p}-page`).hidden = p !== page;
  $('workspace-intro').hidden = page !== 'workspace';
  document.querySelectorAll('[data-page]').forEach(button => {
    const active = button.dataset.page === page;
    button.classList.toggle('active', active);
    if (active) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  });
  $('page-name').textContent = {
    workspace: 'Bàn tính',
    library: 'Kho ma trận',
    history: 'Lịch sử'
  } [page];
  closeMenu();
}

function editorState() {
  return {
    ...editorA.draft(),
    op: $('operation').value,
    b: '',
    bDraft: editorB.draft(),
    k: $('k-value').value,
    digits: Number($('digits').value),
    code: customSolver.source
  };
}

const equations = {
  'LU': 'P · A · Q = L · U',
  'QR': 'A = Q · R',
  'Cholesky': 'P · A · Pᵀ = L · Lᴴ',
  'SVD': 'A = U · Σ · Vᴴ',
  'Trị riêng': 'A · v = λ · v',
  'Giải AX = B': 'A · X = B',
  'Giải hệ bằng RREF': '[A | B]',
  'RREF': 'A → RREF(A)',
  'Biến đổi sơ cấp': 'A → A′',
  'Tính chất ma trận': 'A',
  'Không gian vector': 'Ax = 0',
  'So sánh LU / QR / CG / SD': 'A · X = B',
  'Thuật toán của bạn': 'A · X = B',
  'Biến đổi 2D': 'v → Av',
  'Bình phương tối thiểu': 'min ‖A · X − B‖₂',
  'A + B': 'A + B',
  'A − B': 'A − B',
  'A × B': 'A × B',
  'Chuyển vị': 'Aᵀ',
  'Liên hợp chuyển vị': 'Aᴴ',
  'Thống kê': '‖A‖F · hạng · nnz',
  'Nghịch đảo': 'A⁻¹',
  'Giả nghịch đảo': 'A⁺'
};

function groupFor(op) {
  return Object.keys(groups).find(key => groups[key].includes(op));
}

function selectOperation(op) {
  $('operation').value = op;
  $('operation-badge').hidden = op !== 'Giải AX = B';
  $('b-heading').textContent = ['Giải AX = B', rrefSolve].includes(op) ? 'Ma trận B (vế phải)' : 'Ma trận B';
  $('empty-equation').textContent = equations[op];
  if (displayed && displayed.op !== op) resetResults();
  $('operation-hint').textContent = help[op];
  $('second-input').hidden = !binary.has(op);
  $('row-options').hidden = op !== rowEdit;
  $('custom-options').hidden = op !== custom;
  if (op === custom) void customSolver.start();
  updateRowFields();
  $('k-field').hidden = !['SVD', 'Trị riêng'].includes(op);
  const activeGroup = groupFor(op);
  document.querySelectorAll('[data-group]').forEach(button => {
    const active = button.dataset.group === activeGroup;
    button.classList.toggle('selected', active);
    button.setAttribute('aria-pressed', String(active));
  });
  changed();
}

function updateRowFields() {
  const action = $('row-action').value;
  $('source-row-field').hidden = action === 'scale';
  $('row-factor-field').hidden = action === 'swap';
}

function loadB(name) {
  const matrix = matrices.find(item => item.name === name);
  if (matrix) {
    editorB.load(matrix);
  } else {
    editorB.load(seeds[1]);
  }
}

function uniqueName(base) {
  let name = base.slice(0, 64) || 'A',
    i = 1;
  const taken = () => matrices.some(m => m.name.toLocaleLowerCase() === name.toLocaleLowerCase());
  while (taken()) {
    const suffix = `_${i++}`;
    name = base.slice(0, 64 - suffix.length) + suffix;
  }
  return name;
}

function button(text, handler, cls = 'text-button') {
  const b = document.createElement('button');
  b.className = cls;
  b.textContent = text;
  b.addEventListener('click', handler);
  return b;
}

function renderLibrary() {
  $('library-count').textContent = matrices.length;
  $('library-grid').replaceChildren();
  for (const m of matrices) {
    const card = document.createElement('article');
    card.className = 'card library-card';
    const h = document.createElement('h3');
    h.textContent = m.name;
    const meta = document.createElement('p');
    meta.textContent = m.sparse ? 'Ma trận thưa · COO' :
      `${m.source.trim().split('\n').length} hàng · ma trận đặc`;
    const preview = m.sparse ? document.createElement('pre') : matrixTable(m);
    if (m.sparse) preview.textContent = m.source.split('\n', 8).join('\n');
    const actions = document.createElement('div');
    actions.className = 'component-actions';
    actions.append(button('Mở trong bàn tính', () => {
      editorA.load(m);
      switchPage('workspace');
    }), button('Đổi tên', async () => {
      const name = (await askValue('Tên mới của ma trận', m.name))?.trim();
      if (!name) return;
      if (name.length > 64 || matrices.some(x => x !== m && x.name.toLowerCase() === name
          .toLowerCase())) return toast('Tên đã có hoặc dài hơn 64 ký tự.');
      m.name = name;
      renderLibrary();
      changed();
    }), button('Xóa', async () => {
      if (!await confirmAction(`Xóa ma trận ${m.name} khỏi kho?`)) return;
      matrices = matrices.filter(x => x !== m);
      renderLibrary();
      changed();
    }));
    card.append(h, meta, preview, actions);
    $('library-grid').append(card);
  }
  if (!matrices.length) {
    const empty = document.createElement('p');
    empty.className = 'empty-page';
    empty.textContent = 'Kho đang trống. Lưu một ma trận ở bàn tính để bắt đầu nhé.';
    $('library-grid').append(empty);
  }
}

function renderHistory() {
  $('history-count').textContent = runs.length;
  $('history-list').replaceChildren();
  for (const run of [...runs].reverse()) {
    const card = document.createElement('article');
    card.className = 'card history-card';
    const mark = document.createElement('span');
    mark.className = 'letter-icon lavender';
    mark.textContent = run.op === 'Trị riêng' ? 'λ' : run.op.slice(0, 2);
    const content = document.createElement('div');
    content.className = 'history-info';
    const h = document.createElement('h3');
    h.textContent = `${labels[run.op]||run.op} · ${run.a.name}`;
    const p = document.createElement('p');
    p.textContent = `${run.status}${run.ms!=null?` · ${run.ms.toFixed(2)} ms`:''}`;
    content.append(h, p);
    card.append(mark, content, button('Xem kết quả', () => {
      displayRun(run);
      switchPage('workspace');
    }, 'button outline'));
    $('history-list').append(card);
  }
  if (!runs.length) {
    const empty = document.createElement('p');
    empty.className = 'empty-page';
    empty.textContent = 'Chưa có phép tính nào.';
    $('history-list').append(empty);
  }
}

function selectView(view) {
  document.querySelectorAll('[data-view]').forEach(b => {
    const selected = b.dataset.view === view;
    b.classList.toggle('selected', selected);
    b.setAttribute('aria-selected', String(selected));
    b.tabIndex = selected ? 0 : -1;
    $(`${b.dataset.view}-panel`).hidden = !selected;
  });
  if (view === 'structure') {
    if (displayed?.matrix) drawStructure(displayed.matrix);
    else {
      $('sparsity').getContext('2d').clearRect(0, 0, 420, 300);
      $('structure-label').textContent = displayed ? 'Phiên này chưa lưu dữ liệu trực quan. Chạy lại để xem cấu trúc.' : 'Chạy một phép tính để xem cấu trúc đầu vào A.';
      $('structure-stats').textContent = '';
    }
  }
}

function stepViewer(run) {
  const disclosure = document.createElement('details');
  disclosure.className = 'step-viewer';
  const summary = document.createElement('summary');
  summary.textContent = 'Xem từng bước';
  const status = document.createElement('p');
  status.setAttribute('role', 'status');
  status.setAttribute('aria-atomic', 'true');
  const table = document.createElement('div');
  const controls = document.createElement('div');
  controls.className = 'component-actions';
  let index = 0;
  let timer;
  const previous = button('Bước trước', () => move(-1), 'button outline small');
  const next = button('Bước sau', () => move(1), 'button outline small');
  const play = button('Chạy tự động', () => {
    if (timer) {
      stop();
      return;
    }
    if (index === run.steps.length - 1) index = 0;
    timer = setInterval(() => {
      if (disclosure.isConnected && disclosure.open && disclosure.getClientRects().length) move(1);
      else stop();
    }, 1600);
    play.textContent = 'Tạm dừng';
    render();
  }, 'button outline small');

  function stop() {
    clearInterval(timer);
    timer = undefined;
    play.textContent = 'Chạy tự động';
  }

  function move(direction) {
    index = Math.max(0, Math.min(index + direction, run.steps.length - 1));
    if (index === run.steps.length - 1) stop();
    render();
  }

  function render() {
    const step = run.steps[index];
    status.textContent = `Bước ${index + 1}/${run.steps.length} · ${step.label}`;
    table.replaceChildren(matrixTable(step.matrix, run.digits));
    previous.disabled = index === 0;
    next.disabled = index === run.steps.length - 1;
  }

  controls.append(previous, next, play);
  disclosure.append(summary, status, controls, table);
  disclosure.addEventListener('toggle', () => {
    if (disclosure.open) render();
    else stop();
  });
  return disclosure;
}

function useResult(matrix, operand) {
  if (busy) {
    toast('Chờ phép tính đang chạy hoàn tất trước khi đổi đầu vào.');
    return;
  }
  const editor = operand === 'A' ? editorA : editorB;
  editor.load(matrix, {edited: true});
  switchPage('workspace');
  if (operand === 'A' || binary.has($('operation').value)) {
    editor.field('matrix-name').focus();
    toast(`Đã dùng kết quả làm ${operand}.`);
  } else {
    $('operation').focus();
    toast('Đã nạp B. Chọn phép tính dùng cả A và B để xem ma trận.');
  }
}

function displayRun(run) {
  displayed = run;
  $('empty-result').hidden = true;
  $('result-content').hidden = false;
  $('result-badge').textContent = run.status;
  $('result-badge').className = `badge ${run.status==='Hoàn tất'?'success':'error'}`;
  $('result-time').textContent = run.ms != null ? `${run.ms.toFixed(2)} ms · ${run.a.name}` : run
    .status;
  $('export-report').disabled = false;
  $('download-result').disabled = run.status !== 'Hoàn tất';
  $('jump-to-results').hidden = false;
  const content = $('result-content');
  content.replaceChildren();
  const snapshot = document.createElement('p');
  snapshot.className = 'result-snapshot';
  snapshot.textContent =
    `${labels[run.op]||run.op} · Đầu vào ${run.a.name}${run.b?` và ${run.b.name}`:''}`;
  content.append(snapshot);
  if ((run.op === rrefSolve || run.op === compare || run.op === custom || groups.study.includes(run.op)) && run.details) {
    const classification = document.createElement('p');
    classification.className = 'explanation';
    classification.textContent = run.details;
    content.append(classification);
  }
  if (run.steps?.length > 1) content.append(stepViewer(run));
  const components = run.components || {};
  if (run.op === transform && components['Vector sau biến đổi']) content.append(transformPlot(run));
  const names = Object.keys(components);
  if (names.length) {
    const toolbar = document.createElement('div');
    toolbar.className = 'component-toolbar';
    const label = document.createElement('label');
    label.htmlFor = 'component';
    label.textContent = 'Thành phần';
    const select = document.createElement('select');
    select.id = 'component';
    select.add(new Option('Xem tất cả', ''));
    for (const name of names) select.add(new Option(name, name));
    toolbar.append(label, select);
    content.append(toolbar);
    const list = document.createElement('div');
    content.append(list);
    const render = () => {
      list.replaceChildren();
      for (const name of (select.value ? [select.value] : names)) {
        const block = document.createElement('section');
        block.className = 'component-block';
        const h = document.createElement('h4');
        h.textContent = name;
        const matrix = components[name];
        const useTable = (name.startsWith('Nghiệm') || groups.study.includes(run.op) || ['RREF', rrefSolve].includes(run.op)) && !matrix.sparse;
        const preview = useTable ? matrixTable(matrix, run.digits) : document.createElement('pre');
        if (!useTable) preview.textContent = run.previews?.[name] || matrix.source;
        const actions = document.createElement('div');
        actions.className = 'component-actions';
        actions.append(button('Dùng làm A', () => useResult(matrix, 'A')),
          button('Dùng làm B', () => useResult(matrix, 'B')),
          button('Lưu vào kho', () => {
          const m = structuredClone(components[name]);
          m.name = uniqueName(m.name);
          matrices.push(m);
          renderLibrary();
          changed();
          toast(`Đã lưu ${m.name} vào kho.`);
        }), button('Xuất tệp', () => openResultDownload(run, name, true)));
        block.append(h, preview, actions);
        list.append(block);
      }
    };
    select.addEventListener('change', render);
    render();
    const note = document.createElement('p');
    note.className = 'field-hint';
    note.textContent = 'Hiển thị được làm tròn. Lưu và xuất dùng dữ liệu đầy đủ.';
    content.append(note);
  } else {
    const pre = document.createElement('pre');
    pre.textContent = run.result || 'Phiên này không có thành phần kết quả.';
    content.append(pre);
  }
  $('verify-content').replaceChildren();
  if (run.metrics) {
    for (const [name, value] of Object.entries(run.metrics)) {
      const row = document.createElement('div');
      row.className = 'metric-row';
      const label = document.createElement('span');
      label.textContent = name;
      const number = document.createElement('code');
      number.textContent = value.toExponential(4);
      row.append(label, number);
      $('verify-content').append(row);
    }
    const note = document.createElement('p');
    note.className = 'notice';
    note.textContent =
      'Sai số nhỏ cho thấy phép kiểm chứng tương ứng phù hợp. Điều này không chứng minh mọi bài toán đều có nghiệm ổn định; hãy chú ý ma trận gần suy biến.';
    $('verify-content').append(note);
  } else $('verify-content').textContent = run.verify ||
    'Phép tính này chưa có chỉ số kiểm chứng tự động.';
  const explain = document.createElement('div');
  explain.className = 'explanation';
  explain.textContent =
    `${help[run.op]||''}\n\n${run.details||'Chưa có minh họa từng bước cho phép tính này.'}`;
  $('explain-content').replaceChildren(explain);
  selectView('result');
}

function drawStructure(matrix) {
  const canvas = $('sparsity'),
    ctx = canvas.getContext('2d');
  const colors = getComputedStyle(canvas);
  ctx.clearRect(0, 0, 420, 300);
  ctx.fillStyle = colors.getPropertyValue('--plot-bg').trim();
  ctx.fillRect(0, 0, 420, 300);
  const [m, n] = matrix.shape;
  const scale = Math.min(360 / n, 240 / m),
    x = (420 - n * scale) / 2,
    y = 25;
  ctx.strokeStyle = colors.getPropertyValue('--plot-border').trim();
  ctx.strokeRect(x, y, n * scale, m * scale);
  ctx.fillStyle = colors.getPropertyValue('--plot-dot').trim();
  for (const [i, j] of matrix.positions) ctx.fillRect(x + j * scale, y + i * scale, Math.max(1,
    scale - 1), Math.max(1, scale - 1));
  $('structure-label').textContent = `Ma trận ${matrix.name} · ${m} × ${n}`;
  $('structure-stats').textContent =
    `${matrix.nnz} phần tử khác 0 · Mật độ ${(100*matrix.nnz/(m*n)).toFixed(2)}%${matrix.nnz>15000?' · Hiển thị tối đa 15.000 vị trí':''}.`;
}

document.addEventListener('matrixlab:themechange', () => {
  if (displayed?.matrix && !$('structure-panel').hidden) drawStructure(displayed.matrix);
  document.querySelector('.transform-plot')?.dispatchEvent(new Event('matrixlab:plot-theme'));
});

function project() {
  return {
    schema_version: 1,
    matrices: matrices.map(({
      name,
      source,
      sparse
    }) => ({
      name,
      source,
      sparse
    })),
    runs,
    editor: editorState()
  };
}

function saveLocalProject() {
  clearTimeout(autosaveTimer);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(project()));
  storageFailed = false;
}

function changed() {
  editVersion++;
  clearTimeout(autosaveTimer);
  autosaveTimer = setTimeout(() => {
    try {
      saveLocalProject();
    } catch {
      storageFailed = true;
      toast('Không thể tự lưu. Vào Lịch sử → Sao lưu phiên để tải bản sao.');
    }
  }, 500);
}

function applyProject(data) {
  matrices = data.matrices;
  runs = data.runs;
  renderLibrary();
  renderHistory();
  const editor = data.editor;
  if (editor) {
    editorA.restore(editor);
    if (editor.bDraft) {
      editorB.restore(editor.bDraft);
    } else {
      loadB(editor.b || 'B');
    }
    if (typeof editor.code === 'string') customSolver.restore(editor.code);
    selectOperation(editor.op);
    $('k-value').value = editor.k;
    if ([4, 7, 10, 12].includes(editor.digits)) $('digits').value = editor.digits;
  } else {
    if (matrices.length) editorA.load(matrices[0]);
    loadB('B');
  }
  const latest = runs.at(-1);
  if (latest?.op === $('operation').value) displayRun(latest);
  else resetResults();
  changed();
}

function request(action, payload) {
  if (!engineReady) return Promise.reject(new Error(
    'Bộ tính toán chưa sẵn sàng. Chờ tải xong hoặc thử tải lại.'));
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    pending.set(id, {
      resolve,
      reject
    });
    worker.postMessage({
      id,
      action,
      payload
    });
  });
}

function engineStatus(text, state = '') {
  const status = $('engine-status');
  status.hidden = state === 'ready';
  status.className = `engine-status ${state}`;
  $('engine-text').textContent = text;
}

function bootWorker() {
  engineReady = false;
  engineFailed = false;
  $('calculate').disabled = true;
  $('open-project').disabled = true;
  $('calculate-label').textContent = 'Đang tải bộ tính…';
  worker = new Worker('worker.js?v=custom-solver', {
    type: 'module'
  });
  worker.onmessage = async ({
    data
  }) => {
    if (data.type === 'status') engineStatus(data.text);
    if (busy && pending.has(data.id) && data.type === 'sparse-loading') {
      $('calculate-label').textContent = 'Đang tải SciPy lần đầu…';
    }
    if (busy && pending.has(data.id) && data.type === 'sparse-started') {
      $('calculate-label').textContent = 'Đang tính ma trận thưa…';
    }
    if (data.type === 'ready') {
      engineReady = true;
      engineStatus('', 'ready');
      $('calculate').disabled = false;
      $('open-project').disabled = false;
      $('calculate-label').textContent = 'Bắt đầu tính';
      if (!restoreAttempted) {
        restoreAttempted = true;
        try {
          const saved = localStorage.getItem(STORAGE_KEY);
          if (saved && editVersion <= 1) {
            const captured = editVersion;
            const validated = await request('project', JSON.parse(saved));
            if (captured === editVersion) {
              applyProject(validated);
              toast('Đã khôi phục phiên làm việc gần nhất.');
            }
          }
        } catch {
          toast('Không khôi phục được phiên cũ; dữ liệu mẫu vẫn sẵn sàng.');
        }
      }
    }
    if (data.type === 'init-error') {
      engineFailed = true;
      engineStatus('Không tải được NumPy. Nhấn để thử lại.', 'failed');
      $('calculate').disabled = false;
      $('calculate-label').textContent = 'Tải lại bộ tính toán';
    }
    if (data.type === 'result' || data.type === 'error') {
      const item = pending.get(data.id);
      if (item) {
        pending.delete(data.id);
        data.type === 'result' ? item.resolve(data.result) : item.reject(Object.assign(new Error(data.error), {record: data.record}));
      }
    }
  };
  worker.onerror = () => {
    engineFailed = true;
    engineReady = false;
    engineStatus('Bộ tính toán gặp lỗi. Hãy tải lại.', 'failed');
    $('calculate').disabled = false;
    $('calculate-label').textContent = 'Tải lại bộ tính toán';
    for (const item of pending.values()) item.reject(new Error(
      'Không tải được bộ tính toán. Kiểm tra kết nối Internet rồi thử lại.'));
    pending.clear();
  };
}

function resetResults() {
  displayed = null;
  $('empty-result').hidden = false;
  $('result-content').hidden = true;
  $('result-badge').textContent = 'Chưa tính';
  $('result-badge').className = 'badge';
  $('result-time').textContent = 'Chưa có phiên tính';
  $('export-report').disabled = true;
  $('download-result').disabled = true;
  $('jump-to-results').hidden = true;
  $('verify-content').textContent = 'Chạy một phép tính để xem sai số và kiểm chứng.';
  $('explain-content').textContent = 'Chọn phép tính và chạy để xem giải thích.';
  selectView('result');
}

function setBusy(value) {
  busy = value;
  $('calculate').disabled = value || !engineReady;
  $('calculate-label').textContent = value ? 'Đang tính toán…' : 'Bắt đầu tính';
  $('cancel').hidden = !value;
  $('workspace-page').setAttribute('aria-busy', String(value));
}
async function run() {
  if (engineFailed) {
    worker?.terminate();
    bootWorker();
    return;
  }
  if (busy) return;
  clearError();
  let a, b, op, k, digits;
  try {
    a = editorA.record();
    op = $('operation').value;
    b = binary.has(op) ? editorB.record() : null;
    k = ['SVD', 'Trị riêng'].includes(op) ? Number($('k-value').value) : 0;
    digits = Number($('digits').value);
    if (!Number.isInteger(k) || k < 0) throw new Error('k phải là số nguyên không âm.');
  } catch (error) {
    showError(error.message);
    return;
  }
  const id = crypto.randomUUID();
  const options = op === rowEdit ? {
    rowAction: $('row-action').value,
    targetRow: Number($('target-row').value),
    sourceRow: Number($('source-row').value),
    factor: $('row-factor').value
  } : op === custom ? {source: customSolver.source} : undefined;
  const snapshot = {
    id,
    op,
    a: structuredClone(a),
    b: b ? structuredClone(b) : null,
    k,
    digits,
    options,
    backend: 'NumPy · WebAssembly'
  };
  currentRequest = snapshot;
  setBusy(true);
  try {
    const result = await request('calculate', {
      op,
      a,
      b,
      k,
      digits,
      options
    });
    if (currentRequest !== snapshot) return;
    const run = {
      ...snapshot,
      ...result,
      status: 'Hoàn tất',
      result: Object.entries(result.previews).map(([n, v]) => `${n}\n${v}`).join('\n\n'),
      verify: Object.entries(result.metrics).map(([n, v]) => `${n}: ${v.toExponential(4)}`)
        .join('\n')
    };
    runs.push(run);
    if ($('operation').value === run.op) displayRun(run);
    renderHistory();
    changed();
    toast('Xong rồi! Cùng khám phá kết quả nhé.');
  } catch (error) {
    if (currentRequest !== snapshot) return;
    const run = {
      ...snapshot,
      status: 'Lỗi',
      result: error.message,
      verify: '',
      details: '',
      ms: null,
      components: {}
    };
    runs.push(run);
    if ($('operation').value === run.op) displayRun(run);
    renderHistory();
    showError(error.message);
    changed();
  } finally {
    if (currentRequest === snapshot) {
      currentRequest = null;
      setBusy(false);
    }
  }
}

function cancel() {
  if (!busy) return;
  const snapshot = currentRequest;
  currentRequest = null;
  worker.terminate();
  for (const item of pending.values()) item.reject(new Error('Đã hủy phép tính.'));
  pending.clear();
  const run = {
    ...snapshot,
    status: 'Đã hủy',
    result: 'Người dùng đã dừng phép tính.',
    verify: '',
    details: '',
    ms: null,
    components: {}
  };
  runs.push(run);
  if ($('operation').value === run.op) displayRun(run);
  renderHistory();
  setBusy(false);
  changed();
  toast('Đã dừng phép tính. Đang khởi động lại bộ tính toán.');
  bootWorker();
}
async function exportMatrix(matrix, extension, sheetName) {
  try {
    const name = matrix.name.replace(/[^\p{L}\p{N}_-]/gu, '_') || 'ma-tran';
    if (extension === 'txt') {
      const source = (matrix.sparse ? '# MatrixLab COO\n' : '') + matrix.source;
      download(source, `${name}.txt`, 'text/plain;charset=utf-8');
      return;
    }
    if (extension === 'xlsx') {
      const data = await writeMatrixWorkbook(matrix, sheetName);
      download(data, `${name}.xlsx`, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
      return;
    }
    const result = await request('export', {
      matrix,
      extension
    });
    const bytes = Uint8Array.from(atob(result.data), c => c.charCodeAt(0));
    download(bytes, `${name}.${extension}`);
  } catch (error) {
    toast(error.message);
  }
}

function exportReport(run = displayed) {
  if (!run) return;
  const escape = s => String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  } [c]));
  const body =
    `${run.status}\n${run.backend}\nk = ${run.k}\nThời gian: ${run.ms??'—'} ms\n\nA: ${run.a.name}\n${run.a.source}${run.b?`\n\nB: ${run.b.name}\n${run.b.source}`:''}\n\n${run.result}\n\n${run.verify}\n\n${run.details}${run.options?.source?`\n\nMã thuật toán\n${run.options.source}`:''}`;
  download(
    `<!doctype html><html lang="vi"><meta charset="utf-8"><title>MatrixLab · ${escape(run.op)}</title><style>body{font:16px/1.7 system-ui;margin:40px;color:#30294a}pre{white-space:pre-wrap;padding:24px;background:#f6f3fc;border-radius:16px}</style><h1>MatrixLab · ${escape(run.op)}</h1><p>${escape(run.id)}</p><pre>${escape(body)}</pre>`,
    `MatrixLab_${run.op.replaceAll(' ','_')}.html`, 'text/html;charset=utf-8');
}

function showHelp(about = false) {
  $('help-content').replaceChildren();
  const content = about ? [
    'Nhập và xuất TXT, Excel, CSV, Matrix Market tọa độ hoặc NPZ. Kết quả thưa giữ định dạng COO.',
    'LU và QR thưa dùng khử pivot hàng và phép xoay Givens tự cài trên dữ liệu SciPy. Đầu vào thưa tối đa 50.000 hàng/cột và 400.000 phần tử khác 0. Các phép tính có giới hạn bước và bộ nhớ riêng.',
    'Ở chế độ đặc, QR dùng Householder, SVD dùng Jacobi một phía và giải hệ dùng LU. Trị riêng đặc dùng NumPy. SVD và trị riêng thưa với k > 0 dùng bộ giải SciPy trong miền hỗ trợ.',
    'SciPy được tải ở lần tính thưa đầu tiên. Các phép tính chạy trong trình duyệt. Hãy tải tệp dự án nếu muốn giữ bản sao ngoài bộ nhớ tự lưu.'
  ] : [
    '1. Nhập số vào bảng ô. Enter sang ô kế tiếp, Shift+Enter về ô trước. Số phức dùng dạng 1+2j hoặc 1+2i; ô trống được hiểu là 0. Có thể chuyển sang Văn bản / COO để dán nhiều hàng.',
    '2. Chọn phép tính. Với phép tính hai ma trận, nhập trực tiếp B hoặc nạp dữ liệu từ kho vào vùng B.',
    'Nhập tệp ảnh PNG, JPG hoặc WebP trong vùng A hoặc B để nhận dạng số. Chọn ảnh chỉ chứa ma trận và đối chiếu dữ liệu trước khi dùng.',
    '3. Nhấn Bắt đầu tính (Ctrl+Enter), rồi xem Kết quả, Kiểm chứng, Giải thích hoặc Cấu trúc. Esc dừng tác vụ đang chạy.',
    'Tải kết quả để chọn định dạng và thành phần cần lưu. Để sao lưu cả phiên, vào Lịch sử → Sao lưu phiên và mở lại tệp JSON bằng Mở dự án.',
    'Dữ liệu làm tròn chỉ để xem. Nút lưu/xuất thành phần luôn dùng kết quả đầy đủ.'
  ];
  for (const text of content) {
    const p = document.createElement('p');
    p.textContent = text;
    $('help-content').append(p);
  }
  $('help-dialog').showModal();
}

function closeMenu() {
  const wasOpen = $('sidebar').classList.contains('open');
  $('sidebar').classList.remove('open');
  $('sidebar').removeAttribute('aria-modal');
  $('sidebar').removeAttribute('role');
  $('mobile-shade').hidden = true;
  $('mobile-menu').setAttribute('aria-expanded', 'false');
  document.querySelector('.app-shell').inert = false;
  $('sidebar').inert = matchMedia('(max-width:900px)').matches;
  if (wasOpen) $('mobile-menu').focus();
}
for (const [group, ops] of Object.entries(groups)) {
  const optgroup = document.createElement('optgroup');
  optgroup.label = {
    decomposition: 'Phân rã ma trận',
    eigen: 'Trị riêng',
    solve: 'Giải hệ',
    study: 'Biến đổi & phân tích',
    basic: 'Phép toán cơ bản'
  } [group];
  for (const op of ops) optgroup.append(new Option(labels[op] || op, op));
  $('operation').append(optgroup);
}
document.querySelector('.sidebar .brand').addEventListener('click', event => {
  event.preventDefault();
  switchPage('workspace');
  $('workspace-heading').focus();
});
document.querySelectorAll('[data-page]').forEach(button => button.addEventListener('click', () => {
  switchPage(button.dataset.page);
  $(`${button.dataset.page}-heading`).focus();
}));
document.querySelectorAll('[data-group]').forEach(b => b.addEventListener('click', () => {
  selectOperation(groups[b.dataset.group][0]);
  switchPage('workspace');
  $('operation').focus();
}));
$('jump-to-results').addEventListener('click', () => $('result-title').focus());
$('jump-to-input').addEventListener('click', () => $('operation').focus());
$('operation').addEventListener('change', () => selectOperation($('operation').value));
$('row-action').addEventListener('change', updateRowFields);
$('swap-operands').addEventListener('click', () => {
  const a = editorA.draft();
  const b = editorB.draft();
  editorA.restore(b);
  editorB.restore(a);
  clearError();
  resetResults();
  changed();
  toast('Đã đổi chỗ A và B. Nhấn Bắt đầu tính để tính với dữ liệu mới.');
});

async function storeMatrix(record) {
  const matrix = await request('parse', record);
  const index = matrices.findIndex(item => item.name === matrix.name);
  const duplicate = matrices.some(item => item.name !== matrix.name &&
    item.name.toLowerCase() === matrix.name.toLowerCase());
  if (duplicate) throw new Error('Tên ma trận trùng khi bỏ phân biệt hoa thường.');
  if (index >= 0) {
    if (!await confirmAction(`Cập nhật ma trận ${matrix.name} trong kho?`)) return;
    matrices[index] = matrix;
  } else {
    matrices.push(matrix);
  }
  renderLibrary();
  changed();
  toast(`Đã lưu ${matrix.name} vào kho.`);
}

$('calculate').addEventListener('click', run);
$('cancel').addEventListener('click', cancel);
$('export-report').addEventListener('click', () => exportReport());
document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => selectView(b
  .dataset.view)));
const editorServices = {
  request, changed, showError, clearError, toast,
  canValidate: () => engineReady && !busy,
  confirm: confirmAction,
  store: storeMatrix,
  export: exportMatrix,
  clipboard: async () => {
    try {
      return await navigator.clipboard.readText();
    } catch {
      return askValue('Dán ma trận từ bảng tính hoặc văn bản vào đây:', '', 'Dữ liệu ma trận');
    }
  }
};
const editorA = new MatrixEditor($('a-editor'), 'A', editorServices);
const editorB = new MatrixEditor($('b-editor'), 'B', editorServices);
const customSolver = setupCustomSolver({changed, showError, clearError, confirm: confirmAction, download});
for (const host of [$('a-editor'), $('b-editor')]) {
  host.querySelectorAll('[data-icon]').forEach(element => element.replaceChildren(icon(element.dataset.icon)));
}

document.querySelectorAll('[role=tablist]').forEach(list => list.addEventListener('keydown',
  event => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    const tabs = [...list.querySelectorAll('[role=tab]')];
    let index = tabs.indexOf(document.activeElement);
    if (index < 0) return;
    event.preventDefault();
    index = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : (index + (event
      .key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
    tabs[index].focus();
    tabs[index].click();
  }));
$('save-project').addEventListener('click', () => {
  download(JSON.stringify(project(), null, 2), 'MatrixLab-phien.json', 'application/json');
});
const resultDownloadDialog = $('result-download-dialog');
const resultDownloadFormat = $('result-download-format');
const resultDownloadComponent = $('result-download-component');
let resultToDownload;
const componentFormats = new Set(['csv', 'txt', 'xlsx', 'mtx', 'npz']);

function updateDownloadFields() {
  const component = componentFormats.has(resultDownloadFormat.value);
  $('result-download-component-field').hidden = !component;
  resultDownloadComponent.disabled = !component;
}

function openResultDownload(run, selected, matrixOnly = false) {
  if (run?.status !== 'Hoàn tất') return;
  resultToDownload = run;
  const names = Object.keys(resultToDownload.components || {});
  $('result-download-operation').textContent = labels[resultToDownload.op] || resultToDownload.op;
  resultDownloadComponent.replaceChildren(...names.map(name => new Option(name, name)));
  if (names.includes(selected)) resultDownloadComponent.value = selected;
  for (const option of resultDownloadFormat.options) {
    const component = componentFormats.has(option.value);
    option.disabled = component ? !names.length : matrixOnly;
    option.hidden = matrixOnly && !component;
  }
  resultDownloadFormat.value = names.length ? 'csv' : 'html';
  updateDownloadFields();
  resultDownloadDialog.showModal();
}
$('download-result').addEventListener('click', () => openResultDownload(displayed, $('component')?.value));
resultDownloadFormat.addEventListener('change', updateDownloadFields);
$('result-download-form').addEventListener('submit', event => {
  if (event.submitter?.value !== 'download' || !resultToDownload) return;
  event.preventDefault();
  const run = resultToDownload;
  const format = resultDownloadFormat.value;
  resultDownloadDialog.close();
  if (format === 'html') exportReport(run);
  else if (format === 'latex') {
    download(latexReport(run), 'MatrixLab_loi_giai.tex', 'text/plain;charset=utf-8');
  }
  else {
    const matrix = run.components?.[resultDownloadComponent.value];
    if (matrix) void exportMatrix(matrix, format);
  }
});
resultDownloadDialog.addEventListener('close', () => { resultToDownload = null; });
$('open-project').addEventListener('click', () => $('project-file').click());
$('project-file').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 30 * 1024 * 1024) throw new Error('Tệp dự án vượt giới hạn nhập 30 MB.');
    const extension = file.name.split('.').pop().toLowerCase();
    const captured = editVersion;
    const source = ['txt', 'json', 'matrixlab'].includes(extension) ? (await file.text()).trim() : '';
    if (isMatrixImage(file)) {
      await importImage(file, editorA);
      return;
    }
    if (extension === 'xlsx' || (extension === 'txt' && !source.startsWith('{')) ||
        ['csv', 'mtx', 'npz'].includes(extension)) {
      const [a, b] = extension === 'xlsx'
        ? await Promise.all((await readWorkbookMatrices(file)).map(record => request('parse', record)))
        : [extension === 'txt' ? await request('parse', textMatrixRecord(source, 'A')) :
          await readMatrixUpload(file, extension, 'A')];
      if (busy || captured !== editVersion) throw new Error('Phiên làm việc vừa thay đổi. Hãy mở lại tệp.');
      const target = b ? 'ma trận A và B' : 'ma trận A';
      if (!await confirmAction(`Nạp dữ liệu từ tệp vào ${target}?`)) return;
      if (busy || captured !== editVersion) throw new Error('Phiên làm việc vừa thay đổi. Hãy mở lại tệp.');
      editorA.load(a, {edited: true});
      if (b) editorB.load(b, {edited: true});
      switchPage('workspace');
      toast(`Đã nạp ${target} từ ${file.name}.`);
      return;
    }
    if (!['json', 'matrixlab', 'txt'].includes(extension)) {
      throw new Error('Chọn tệp phiên, tệp ma trận hoặc ảnh được hỗ trợ.');
    }
    const parsed = JSON.parse(source);
    const data = await request('project', parsed);
    if (busy) throw new Error('Dừng phép tính trước khi mở dự án.');
    if (!await confirmAction(
        'Thay phiên làm việc hiện tại bằng dự án này? Hãy tải bản sao nếu cần giữ phiên cũ.'))
      return;
    applyProject(data);
    toast(`Đã mở ${file.name}.`);
  } catch (error) {
    toast(`Không mở được dự án: ${error.message}`);
  } finally {
    event.target.value = '';
  }
});
const resizeHandle = $('sidebar-resize');
const desktopSidebar = matchMedia('(width > 900px)');
const sidebarMin = 216;
const sidebarMax = () => Math.floor(Math.min(400, document.documentElement.clientWidth * .34));
const sidebarWidth = () => Math.round($('sidebar').getBoundingClientRect().width);
let sidebarDrag = null;

function reportSidebarWidth() {
  resizeHandle.setAttribute('aria-valuemin', sidebarMin);
  resizeHandle.setAttribute('aria-valuemax', Math.max(sidebarMin, sidebarMax()));
  resizeHandle.setAttribute('aria-valuenow', sidebarWidth());
}

function setSidebarWidth(width) {
  const pixels = Math.max(sidebarMin, Math.min(width, sidebarMax()));
  document.documentElement.style.setProperty('--preferred-sidebar-width', `${pixels}px`);
  reportSidebarWidth();
}

new ResizeObserver(reportSidebarWidth).observe($('sidebar'));
resizeHandle.addEventListener('pointerdown', event => {
  if (!desktopSidebar.matches || !event.isPrimary || event.button !== 0) return;
  sidebarDrag = {id: event.pointerId, x: event.clientX, width: sidebarWidth(), moved: false};
  resizeHandle.setPointerCapture(event.pointerId);
  document.documentElement.classList.add('sidebar-resizing');
});
resizeHandle.addEventListener('pointermove', event => {
  if (sidebarDrag?.id !== event.pointerId) return;
  const delta = event.clientX - sidebarDrag.x;
  if (Math.abs(delta) >= 3) sidebarDrag.moved = true;
  if (sidebarDrag.moved) setSidebarWidth(sidebarDrag.width + delta);
});
resizeHandle.addEventListener('pointerup', event => {
  if (sidebarDrag?.id !== event.pointerId || sidebarDrag.moved) return;
  setSidebarWidth(sidebarWidth() >= sidebarMax() - 2 ? sidebarMin : sidebarMax());
});
resizeHandle.addEventListener('lostpointercapture', () => {
  sidebarDrag = null;
  document.documentElement.classList.remove('sidebar-resizing');
});
resizeHandle.addEventListener('keydown', event => {
  const sizes = {ArrowLeft: sidebarWidth() - 16, ArrowRight: sidebarWidth() + 16,
    Home: sidebarMin, End: sidebarMax()};
  if (!Object.hasOwn(sizes, event.key)) return;
  event.preventDefault();
  setSidebarWidth(sizes[event.key]);
});
let importTarget = editorA;
let imageImportBusy = false;
let imageReview;
const reviewDialog = $('image-review');

function isMatrixImage(file) {
  return /\.(png|jpe?g|webp)$/i.test(file.name) || /^image\/(png|jpeg|webp)$/.test(file.type);
}

async function readMatrixUpload(file, extension, target) {
  if (extension === 'txt') return request('parse', textMatrixRecord(await file.text(), target));
  if (extension === 'xlsx') {
    const [record] = await readWorkbookMatrices(file, target);
    return request('parse', record);
  }
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (let i = 0; i < bytes.length; i += 8192) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
  }
  return request('import', {filename: file.name, data: btoa(binary)});
}

async function importImage(file, editor) {
  if (imageImportBusy) throw new Error('Đang nhận dạng ảnh. Vui lòng chờ.');
  if (!engineReady || busy) throw new Error('Hãy chờ bộ tính toán sẵn sàng trước khi đọc ảnh.');
  const version = editVersion;
  imageImportBusy = true;
  toast(`Đang nhận dạng ảnh cho ma trận ${editor.operand}…`);
  let source;
  try {
    source = await readMatrixImage(file);
  } finally {
    imageImportBusy = false;
  }
  if (version !== editVersion || busy) throw new Error('Đầu vào vừa thay đổi hoặc đang tính. Hãy chọn lại ảnh.');
  const url = URL.createObjectURL(file);
  imageReview = {editor, version, url};
  $('image-review-title').textContent = `Kiểm tra dữ liệu cho ma trận ${editor.operand}`;
  $('image-review-preview').src = url;
  $('image-review-source').value = source;
  $('image-review-error').textContent = source.includes('?') ? 'Dấu ? là chữ số chưa đọc chắc. Hãy nhìn ảnh và điền lại.' : source ? '' :
    'Không nhận dạng được số. Bạn có thể nhập dữ liệu theo ảnh hoặc thử ảnh rõ hơn.';
  reviewDialog.showModal();
  $('image-review-source').focus();
}

$('image-review-cancel').addEventListener('click', () => reviewDialog.close());
reviewDialog.addEventListener('close', () => {
  if (!imageReview) return;
  $('image-review-preview').removeAttribute('src');
  URL.revokeObjectURL(imageReview.url);
  imageReview = undefined;
});
$('image-review-form').addEventListener('submit', async event => {
  event.preventDefault();
  const review = imageReview;
  if (!review || $('image-review-apply').disabled) return;
  $('image-review-apply').disabled = true;
  try {
    if (review.version !== editVersion || busy) throw new Error('Phiên đã thay đổi. Hãy chọn lại ảnh.');
    const source = $('image-review-source').value.trim();
    if (!source) throw new Error('Hãy nhập ít nhất một hàng số.');
    if (source.includes('?')) throw new Error('Còn dấu ? chưa điền. Hãy nhìn ảnh và thay bằng chữ số đúng.');
    const matrix = await request('parse', {name: review.editor.operand, source, sparse: false});
    if (!reviewDialog.open || imageReview !== review) return;
    if (review.version !== editVersion || busy) throw new Error('Phiên đã thay đổi. Hãy chọn lại ảnh.');
    review.editor.load(matrix, {edited: true});
    reviewDialog.close();
    toast(`Đã nhập dữ liệu ảnh vào ${review.editor.operand}.`);
  } catch (error) {
    if (reviewDialog.open && imageReview === review) $('image-review-error').textContent = error.message;
  } finally {
    $('image-review-apply').disabled = false;
  }
});

for (const [id, editor] of [['import-matrix', editorA], ['b-import-matrix', editorB]]) {
  $(id).addEventListener('click', () => {
    if (imageImportBusy) {
      toast('Đang nhận dạng ảnh. Vui lòng chờ.');
      return;
    }
    importTarget = editor;
    $('matrix-file').click();
  });
}
$('matrix-file').addEventListener('change', async event => {
  const editor = importTarget;
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 10 * 1024 * 1024) throw new Error(
    'Tệp ma trận vượt giới hạn nhập 10 MB.');
    if (isMatrixImage(file)) {
      await importImage(file, editor);
      return;
    }
    const captured = editVersion;
    const extension = file.name.split('.').pop().toLowerCase();
    const m = await readMatrixUpload(file, extension, editor.operand);
    if (busy || captured !== editVersion) throw new Error('Phiên làm việc vừa thay đổi. Hãy chọn lại tệp.');
    m.name = uniqueName(m.name);
    matrices.push(m);
    renderLibrary();
    editor.load(m, {edited: true});
    toast(`Đã nhập ${m.name}.`);
  } catch (error) {
    showError(error.message, undefined, editor);
  } finally {
    event.target.value = '';
  }
});
document.querySelectorAll('[data-example]').forEach(b => b.addEventListener('click', () => {
  const key = b.dataset.example;
  const m = key === 'rotation' ? {
    name: 'R',
    source: '0 -1\n1 0',
    sparse: false
  } : key === 'sparse' ? seeds[2] : seeds[0];
  editorA.load(m);
  selectOperation(key === 'rotation' ? 'Trị riêng' : 'LU');
  switchPage('workspace');
  b.closest('details')?.removeAttribute('open');
  $('operation').focus();
  toast('Đã nạp ma trận mẫu.');
}));
$('new-matrix').addEventListener('click', () => {
  editorA.load({
    name: uniqueName('A'),
    source: '0 0 0\n0 0 0\n0 0 0',
    sparse: false
  });
  switchPage('workspace');
});
$('clear-history').addEventListener('click', async () => {
  if (!runs.length) return;
  if (!await confirmAction('Xóa toàn bộ lịch sử? Kho ma trận vẫn được giữ.')) return;
  runs = [];
  renderHistory();
  resetResults();
  changed();
});
$('help-button').addEventListener('click', () => showHelp());
$('about-button').addEventListener('click', () => showHelp(true));
document.querySelectorAll('.close-dialog').forEach(b => b.addEventListener('click', () => $(
  'help-dialog').close()));
$('mobile-menu').addEventListener('click', () => {
  const open = !$('sidebar').classList.contains('open');
  if (!open) {
    closeMenu();
    return;
  }
  $('sidebar').inert = false;
  $('sidebar').classList.add('open');
  $('sidebar').setAttribute('role', 'dialog');
  $('sidebar').setAttribute('aria-modal', 'true');
  $('mobile-shade').hidden = false;
  $('mobile-menu').setAttribute('aria-expanded', 'true');
  document.querySelector('.app-shell').inert = true;
  $('close-menu').focus();
});
$('mobile-shade').addEventListener('click', closeMenu);
$('close-menu').addEventListener('click', closeMenu);
$('sidebar').addEventListener('keydown', event => {
  if (event.key !== 'Tab' || !$('sidebar').classList.contains('open')) return;
  const focusable = [...$('sidebar').querySelectorAll('button,a[href]')].filter(el => !el
    .disabled && el.getClientRects().length);
  const first = focusable[0],
    last = focusable.at(-1);
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
});
matchMedia('(max-width:900px)').addEventListener('change', closeMenu);
closeMenu();
for (const id of ['k-value', 'digits']) $(id).addEventListener('input', changed);
window.addEventListener('keydown', event => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    event.preventDefault();
    if (engineReady) run();
  }
  if (event.key === 'Escape') {
    closeMenu();
    if (busy) cancel();
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault();
    if (!resultDownloadDialog.open) $('download-result').click();
  }
});
window.addEventListener('beforeunload', event => {
  if (storageFailed || busy) {
    event.preventDefault();
    event.returnValue = '';
  }
});
editorA.load(seeds[0]);
loadB('B');
renderLibrary();
renderHistory();
selectOperation('LU');
editVersion = 0;
clearTimeout(autosaveTimer);
bootWorker();
setupAccount({
  snapshot() {
    if (!engineReady || busy) throw new Error('Chờ bộ tính sẵn sàng và phép tính kết thúc để lưu.');
    return project();
  },
  async restore(data, stillSignedIn) {
    if (!engineReady || busy) throw new Error('Chờ bộ tính sẵn sàng và phép tính kết thúc để mở bản lưu.');
    const captured = editVersion;
    const verified = await request('project', data);
    if (!stillSignedIn() || busy || captured !== editVersion) {
      throw new Error('Phiên làm việc vừa thay đổi. Hãy mở lại bản lưu.');
    }
    applyProject(verified);
    toast('Đã mở bản lưu từ tài khoản.');
  },
  confirm: confirmAction,
  beforeRedirect() {
    if (busy) throw new Error('Chờ phép tính kết thúc để đăng nhập.');
    if (!editVersion) return;
    try {
      saveLocalProject();
    } catch {
      storageFailed = true;
      throw new Error('Không tự lưu được phiên hiện tại. Hãy tải bản sao dự án trước.');
    }
  }
});
