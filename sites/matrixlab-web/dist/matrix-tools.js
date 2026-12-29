const cells = record => record.source.trim().split(/\s+/).map(Number);

export function transformPlot(run) {
  const panel = document.createElement('section');
  panel.className = 'transform-plot';
  const heading = document.createElement('h4');
  heading.textContent = 'Lưới và vector 2D';
  const controls = document.createElement('div');
  controls.className = 'tool-fields';
  const live = document.createElement('details');
  const summary = document.createElement('summary');
  summary.textContent = 'Thử thay đổi A và B trên đồ thị';
  const initial = [...cells(run.matrix), ...cells(run.components['Vector ban đầu'])];
  const fields = ['A₁₁', 'A₁₂', 'A₂₁', 'A₂₂', 'B₁', 'B₂'].map((name, index) => {
    const label = document.createElement('label');
    label.textContent = name;
    const input = document.createElement('input');
    input.type = 'number';
    input.step = 'any';
    input.value = initial[index];
    label.append(input);
    controls.append(label);
    return input;
  });
  live.append(summary, controls);
  const status = document.createElement('p');
  status.className = 'field-hint';
  status.setAttribute('role', 'status');
  const plots = document.createElement('div');
  plots.className = 'transform-plots';
  function makeCanvas(title) {
    const figure = document.createElement('figure');
    const caption = document.createElement('figcaption');
    caption.textContent = title;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 320;
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', title);
    figure.append(caption, canvas);
    plots.append(figure);
    return canvas;
  }
  const before = makeCanvas('Trước biến đổi · B');
  const after = makeCanvas('Sau biến đổi · AB');
  function draw() {
    const [a, b, c, d, x, y] = fields.map(field => field.valueAsNumber);
    const coefficientScale = Math.max(1, Math.abs(a), Math.abs(b), Math.abs(c), Math.abs(d));
    const transformed = [a * x + b * y, c * x + d * y];
    if ([a, b, c, d, x, y, ...transformed].some(value => !Number.isFinite(value))) {
      status.textContent = 'Nhập đủ số thực hữu hạn và kiểm tra tích AB.';
      for (const canvas of [before, after]) canvas.getContext('2d').clearRect(0, 0, 320, 320);
      return;
    }
    const scale = Math.max(coefficientScale, Math.abs(x), Math.abs(y), ...transformed.map(Math.abs));
    const zoom = 36;
    const identity = (u, v) => [u / scale, v / scale];
    const mapping = (u, v) => [(a / scale) * u + (b / scale) * v, (c / scale) * u + (d / scale) * v];
    const normalized = vector => vector.map(value => value / scale);
    drawGrid(before, identity, normalized([x, y]), zoom);
    drawGrid(after, mapping, normalized(transformed), zoom);
    const format = vector => vector.map(value => Number(value.toPrecision(run.digits || 7))).join(', ');
    before.setAttribute('aria-label', 'Vector trước biến đổi: ' + format([x, y]));
    after.setAttribute('aria-label', 'Vector sau biến đổi: ' + format(transformed));
    status.textContent = 'B = (' + format([x, y]) + ') → AB = (' + format(transformed) + ').';
  }
  panel.append(heading, plots, status, live);
  panel.addEventListener('input', draw);
  // The panel is inserted before a frame so computed theme colors are available.
  requestAnimationFrame(draw);
  panel.addEventListener('matrixlab:plot-theme', draw);
  return panel;
}

function drawGrid(canvas, map, vector, zoom) {
  const ctx = canvas.getContext('2d');
  const styles = getComputedStyle(canvas);
  const ink = styles.color;
  const accent = styles.getPropertyValue('--primary').trim() || ink;
  ctx.clearRect(0, 0, 320, 320);
  const point = ([x, y]) => [160 + x * zoom, 160 - y * zoom];
  function line(from, to) {
    ctx.beginPath();
    ctx.moveTo(...point(from));
    ctx.lineTo(...point(to));
    ctx.stroke();
  }
  ctx.strokeStyle = ink;
  for (let offset = -2; offset <= 2; offset++) {
    ctx.globalAlpha = offset === 0 ? .55 : .22;
    ctx.lineWidth = offset === 0 ? 2 : 1;
    line(map(offset, -2), map(offset, 2));
    line(map(-2, offset), map(2, offset));
  }
  ctx.globalAlpha = 1;
  ctx.strokeStyle = ctx.fillStyle = accent;
  ctx.lineWidth = 3;
  line([0, 0], vector);
  const [tipX, tipY] = point(vector);
  const angle = Math.atan2(tipY - 160, tipX - 160);
  const length = Math.min(11, Math.hypot(tipX - 160, tipY - 160) / 2);
  ctx.beginPath();
  if (length < 2) ctx.arc(tipX, tipY, 3, 0, 2 * Math.PI);
  else {
    ctx.moveTo(tipX, tipY);
    ctx.lineTo(tipX - length * Math.cos(angle - .48), tipY - length * Math.sin(angle - .48));
    ctx.lineTo(tipX - length * Math.cos(angle + .48), tipY - length * Math.sin(angle + .48));
  }
  ctx.fill();
}

export function latexReport(run) {
  const sections = [
    ['Phương pháp', [run.op, run.backend, 'Thời gian: ' + (run.ms ?? '—') + ' ms', run.details].filter(Boolean).join('\n')],
    ['Đầu vào A', run.a.name + '\n' + run.a.source]
  ];
  if (run.b) sections.push(['Đầu vào B', run.b.name + '\n' + run.b.source]);
  if (run.options?.source) sections.push(['Mã thuật toán', run.options.source]);
  const components = Object.entries(run.components || {});
  const output = components.length ? components.map(([name, record]) => name + '\n' + record.source).join('\n\n') : run.result;
  sections.push(['Kết quả', output || '—']);
  sections.push(['Kiểm chứng', run.verify || 'Chưa có chỉ số kiểm chứng tự động.']);
  if (run.steps?.length) {
    sections.push(['Các bước', run.steps.map((step, index) =>
      (index + 1) + '. ' + step.label + '\n' + step.matrix.source).join('\n\n')]);
  }
  const safe = text => String(text).replace(/\\end\s*\{\s*Verbatim\s*\}/g, '[end Verbatim]');
  const body = sections.map(([title, text]) => '\\section*{' + title + '}\n' +
    '\\begin{Verbatim}[breaklines,breakanywhere,fontsize=\\small]\n' + safe(text) +
    '\n\\end{Verbatim}').join('\n\n');
  return [
    '% !TeX program = xelatex',
    '\\documentclass[11pt,a4paper]{article}',
    '\\usepackage[margin=22mm]{geometry}',
    '\\usepackage{fontspec}',
    '\\setmainfont{TeX Gyre Termes}',
    '\\IfFontExistsTF{DejaVu Sans Mono}{\\setmonofont{DejaVu Sans Mono}}{\\setmonofont{TeX Gyre Cursor}}',
    '\\usepackage{fvextra}',
    '\\begin{document}',
    '\\section*{MatrixLab}',
    body,
    '\\end{document}',
    ''
  ].join('\n');
}
