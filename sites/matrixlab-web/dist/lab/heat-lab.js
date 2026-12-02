import { HeatPlate } from './heat-system.js';

const panel = document.getElementById('heat-lab');
const get = id => panel.querySelector('#' + id);
const fields = Object.fromEntries(['top', 'right', 'bottom', 'left'].map(edge => [edge, get('heat-' + edge)]));
const controls = get('heat-settings');
const runButton = get('heat-run');
const pauseButton = get('heat-pause');
const stepButton = get('heat-step');
const status = get('heat-status');
const format = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });
const tolerance = 1e-5;
const config = {tolerance, maxSteps: 4000};
const stops = [[37, 24, 80], [67, 56, 162], [142, 96, 186], [219, 116, 126], [250, 167, 106], [255, 235, 177]];
let plate, runs, timer, limit;

function color(value) {
  const scaled = Math.max(0, Math.min(stops.length - 1, value / limit * (stops.length - 1)));
  const low = Math.floor(scaled);
  const high = Math.min(stops.length - 1, low + 1);
  const fraction = scaled - low;
  return stops[low].map((channel, i) => Math.round(channel + fraction * (stops[high][i] - channel)));
}

function temperatureAt(row, col, values) {
  const {size, edges} = plate;
  const horizontal = row === 0 ? edges.top : row === size + 1 ? edges.bottom : null;
  const vertical = col === 0 ? edges.left : col === size + 1 ? edges.right : null;
  if (horizontal !== null && vertical !== null) return (horizontal + vertical) / 2;
  return horizontal ?? vertical ?? values[(row - 1) * size + col - 1];
}

function paint(method, run) {
  const canvas = get('heat-' + method);
  const ctx = canvas.getContext('2d');
  const extent = plate.size + 2;
  if (canvas.width !== extent || canvas.height !== extent) canvas.width = canvas.height = extent;
  const pixels = ctx.createImageData(extent, extent);
  for (let i = 0; i < extent ** 2; i++) {
    const value = temperatureAt(Math.floor(i / extent), i % extent, run.x);
    pixels.data.set([...color(value), 255], i * 4);
  }
  ctx.putImageData(pixels, 0, 0);
  const residual = run.history.at(-1);
  get('heat-' + method + '-step').textContent = run.history.length - 1;
  get('heat-' + method + '-res').textContent = residual.toExponential(2);
}

function render() {
  paint('cg', runs.cg);
  paint('sd', runs.sd);
  get('heat-start-guide').hidden = Boolean(timer) || runs.cg.history.length > 1 || runs.cg.done;
  const finished = Object.values(runs).every(run => run.done);
  runButton.disabled = Boolean(timer) || finished;
  stepButton.disabled = Boolean(timer) || finished;
  pauseButton.disabled = !timer;
}

function stop() {
  clearInterval(timer);
  timer = undefined;
}

function reset() {
  stop();
  const edges = Object.fromEntries(Object.entries(fields).map(([edge, input]) => [edge, Number(input.value)]));
  plate = new HeatPlate(Number(get('heat-size').value), edges);
  runs = {
    cg: new Iteration(plate, new ConjugateGradient(), config),
    sd: new Iteration(plate, new SteepestDescent(), config)
  };
  limit = Math.max(1, ...Object.values(edges));
  get('heat-max').textContent = format.format(limit) + ' °C';
  get('heat-mid').textContent = format.format(limit / 2) + ' °C';
  status.textContent = Object.values(edges).every(value => value === 0)
    ? 'Mọi cạnh bằng 0 °C. Nghiệm ban đầu đã đạt dung sai.'
    : 'Sẵn sàng. Nhấn Chạy để bắt đầu.';
  render();
}

function advance(count) {
  try {
    for (const run of Object.values(runs)) {
      for (let i = 0; i < count && !run.done; i++) run.step();
    }
    if (Object.values(runs).every(run => run.done)) {
      stop();
      status.textContent = convergenceSummary(runs.cg, runs.sd, tolerance);
    }
  } catch (error) {
    stop();
    status.textContent = error.message;
  }
  render();
}

controls.addEventListener('submit', event => {
  event.preventDefault();
  reset();
});
get('heat-reset').addEventListener('click', () => {
  if (controls.reportValidity()) reset();
});
runButton.addEventListener('click', () => {
  timer = setInterval(() => advance(8), 65);
  status.textContent = 'Đang chạy cả hai bộ giải.';
  render();
});
pauseButton.addEventListener('click', () => {
  stop();
  status.textContent = 'Đã tạm dừng.';
  render();
});
stepButton.addEventListener('click', () => advance(1));
document.addEventListener('matrixlab:experimentchange', ({detail}) => {
  if (detail !== 'heat-tab' && timer) {
    stop();
    status.textContent = 'Đã tạm dừng.';
    render();
  }
});
reset();
