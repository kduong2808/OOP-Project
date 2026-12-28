// node benchmarks/lab_runs.mjs
// Steps against the condition number, and the convergence bounds checked at every step.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const { ExperimentConfig, LinearExperiment } = createRequire(import.meta.url)('../sites/matrixlab-web/dist/lab/experiment.js');
const out = name => fileURLToPath(new URL(`./results/${name}`, import.meta.url));
const SETTINGS = { tolerance: 1e-9, maxSteps: 100000, seed: 42 }; // the default 4000 is too small for SD from n = 64
const dot = (x, y) => x.reduce((sum, v, i) => sum + v * y[i], 0);

function measure(n) {
  const preset = { name: 'Ma trận Poisson', size: n, diagonal: 2, off: -1, solution: 'random' };
  const config = new ExperimentConfig({ ...SETTINGS, sizes: [n], presets: [preset] });
  const angle = Math.PI / (2 * (n + 1));
  const kappa = 1 / Math.tan(angle) ** 2;
  return new LinearExperiment(config).createRuns().map((run, i) => {
    const method = ['SD', 'CG'][i];
    const energy = () => { // ‖x − x*‖_A
      const e = run.x.map((v, j) => v - run.system.exact[j]);
      return Math.sqrt(dot(e, run.system.apply(e)));
    };
    const root = Math.sqrt(kappa);
    const bound = k => method === 'SD' ? ((kappa - 1) / (kappa + 1)) ** k : Math.min(1, 2 * ((root - 1) / (root + 1)) ** k);
    const start = energy();
    let worst = 0, reached = 1, at4000 = null;
    while (!run.done) {
      run.step();
      const k = run.history.length - 1;
      reached = energy() / start;
      if (reached > 1e-13) worst = Math.max(worst, reached / bound(k)); // below this rounding dominates
      if (k === 4000) at4000 = run.history.at(-1);
    }
    let allowed = 0;
    while (bound(allowed) > Math.max(reached, 1e-13)) allowed++;
    return { n, kappa, method, steps: run.history.length - 1, residual: run.history.at(-1), error: run.solutionError(),
      energy_ratio: reached, bound_steps: allowed, worst_ratio_to_bound: worst, residual_at_4000: at4000 };
  });
}

const rows = [8, 16, 32, 64, 128].flatMap(measure);
const header = Object.keys(rows[0]);
writeFileSync(out('lab_steps.csv'), [header, ...rows.map(r => header.map(h => r[h] ?? ''))].map(r => r.join(',')).join('\n') + '\n');
console.table(rows);
