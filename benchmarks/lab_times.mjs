// node benchmarks/lab_times.mjs
// Time, steps, residual and solution error of CG and SD in the lab: six presets, four more
// condition numbers, four heat grids. Every run uses fresh objects; the time is a median.
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const lab = new URL('../sites/matrixlab-web/dist/lab/', import.meta.url);
const require = createRequire(import.meta.url);
Object.assign(globalThis, require(fileURLToPath(new URL('solver.js', lab))), require(fileURLToPath(new URL('experiment.js', lab))));
// The browser loads this module as is; Node reads the same source through a data URL.
const { HeatPlate } = await import('data:text/javascript,' + encodeURIComponent(readFileSync(new URL('heat-system.js', lab), 'utf8')));

const settings = JSON.parse(readFileSync(new URL('config.json', lab), 'utf8'));
const EDGES = { top: 100, right: 50, bottom: 15, left: 30 };
const heatSettings = { tolerance: 1e-5, maxSteps: 4000 };
const poisson = n => ({ name: 'Ma trận Poisson', size: n, diagonal: 2, off: -1, solution: 'random' });

const cases = [
  ...settings.presets.map(preset => ['preset', preset.name, preset.size, settings, () => new TridiagonalSystem(preset, settings.seed)]),
  // n = 32 is the preset 'Ma trận Poisson' above, so it is not measured twice.
  ...[8, 16, 64, 128].map(n => ['kappa', 'Poisson 1D', n, { ...settings, maxSteps: 100000 }, () => new TridiagonalSystem(poisson(n), settings.seed)]),
  ...[8, 16, 24, 32].map(n => ['heat', 'Tấm nhiệt', n, heatSettings, () => new HeatPlate(n, EDGES)]),
];

function solve(system, method, config) {
  const run = new Iteration(system, method, config);
  while (!run.done) run.step();
  return run;
}

const rows = [];
for (const [group, name, n, config, create] of cases) {
  const system = create();
  for (const [label, Method] of [['CG', ConjugateGradient], ['SD', SteepestDescent]]) {
    const warm = performance.now(); // let the engine compile the loop
    do solve(system, new Method(), config); while (performance.now() - warm < 200);
    const times = [];
    let last;
    while (times.length < 9 || (times.length < 201 && times.reduce((a, b) => a + b) < 300)) {
      const start = performance.now();
      last = solve(system, new Method(), config);
      times.push(performance.now() - start);
    }
    times.sort((a, b) => a - b);
    rows.push({ group, name, n, method: label, repeats: times.length, median_ms: times[times.length >> 1], min_ms: times[0],
      steps: last.history.length - 1, relative_residual: last.history.at(-1),
      solution_error: system.exact ? last.solutionError() : '' });
  }
}
const header = Object.keys(rows[0]);
writeFileSync(fileURLToPath(new URL('./results/lab_times.csv', import.meta.url)),
  [header, ...rows.map(row => header.map(key => row[key]))].map(row => row.join(',')).join('\n') + '\n');
console.table(rows);
