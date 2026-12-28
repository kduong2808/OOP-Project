// Run: node --test sites/matrixlab-web/test_lab.mjs
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const lab = createRequire(import.meta.url)('./dist/lab/experiment.js');
Object.assign(globalThis, lab); // in the browser these are classic scripts sharing one scope
const { ExperimentConfig, Experiment, LinearExperiment, benchmark } = lab;
const {
  TridiagonalSystem, SymmetricTridiagonal, Iteration, ConjugateGradient, SteepestDescent,
  InvalidSystemError, InvalidConfigError, IterationError, errorRecord
} = globalThis;
const { HeatPlate } = await import('./dist/lab/heat-system.js');
const { HeatExperiment } = await import('./dist/lab/heat-experiment.js');

const text = readFileSync(new URL('./dist/lab/config.json', import.meta.url), 'utf8');
const base = () => ExperimentConfig.parse(text);
const limits = { tolerance: 1e-9, maxSteps: 4000 };
const finish = run => { while (!run.done) run.step(); return run; };
// K02 as a plain object: Iteration needs only n, b, apply (and exact for the error).
const k02 = () => ({
  n: 2, b: Float64Array.of(6, 7), exact: Float64Array.of(1, 2),
  apply: x => Float64Array.of(4 * x[0] + x[1], x[0] + 3 * x[1])
});
const close = (actual, expected, eps) => actual.forEach((v, i) => assert.ok(Math.abs(v - expected[i]) <= eps, `${v} vs ${expected[i]}`));

test('C01 CG solves K02 in two steps', () => {
  const run = finish(new Iteration(k02(), new ConjugateGradient(), limits));
  assert.equal(run.history.length - 1, 2);
  close(run.x, [1, 2], 1e-12);
});

test('C02 SD solves K02 within the tolerance', () => {
  const run = finish(new Iteration(k02(), new SteepestDescent(), limits));
  assert.equal(run.history.length - 1, 13);
  close(run.x, [1, 2], 1e-8);
});

test('C03 zero right side stops at step 0 without dividing by zero', () => {
  const zero = base().presets.find(p => p.solution === 'zero');
  for (const method of [new ConjugateGradient(), new SteepestDescent()]) {
    const run = new Iteration(new TridiagonalSystem(zero, 42), method, limits);
    assert.equal(run.done, true);
    assert.deepEqual(run.history, [0]);
    run.step();
    assert.deepEqual(run.history, [0]);
    assert.ok(run.x.every(v => v === 0));
  }
});

test('C04 the step limit is a boundary: 31 steps are not enough, 32 are', () => {
  const poisson = base().presets.find(p => p.name === 'Ma trận Poisson');
  const at = maxSteps => finish(new Iteration(new TridiagonalSystem(poisson, 42), new ConjugateGradient(), { tolerance: 1e-9, maxSteps }));
  assert.equal(at(31).history.length - 1, 31);
  assert.ok(at(31).history.at(-1) > 1e-9);
  assert.equal(at(32).history.length - 1, 32);
  assert.ok(at(32).history.at(-1) <= 1e-9);
  assert.equal(at(33).history.length - 1, 32);
});

test('C05 a failed step keeps the previous state', () => {
  const indefinite = { n: 2, b: Float64Array.of(1, 1), apply: x => Float64Array.of(x[0], -3 * x[1]) };
  const run = new Iteration(indefinite, new ConjugateGradient(), limits);
  assert.throws(() => run.step(), error => error instanceof IterationError && error.code === 'NOT_POSITIVE_DEFINITE');
  assert.deepEqual([...run.x], [0, 0]);
  assert.equal(run.history.length, 1);
});

test('L08 the diagonal condition is a boundary', () => {
  assert.throws(() => new SymmetricTridiagonal(3, 1.999, -1), InvalidSystemError);
  assert.doesNotThrow(() => new SymmetricTridiagonal(3, 2, -1));
  assert.throws(() => new SymmetricTridiagonal(0, 2, -1), InvalidSystemError);
});

test('C06 Iteration works with a stub direction method', () => {
  const calls = [];
  const stub = { direction(residual, previous, beta) { calls.push(beta); return residual.slice(); } };
  const run = finish(new Iteration(k02(), stub, limits));
  const reference = finish(new Iteration(k02(), new SteepestDescent(), limits));
  assert.deepEqual(run.history, reference.history);
  assert.equal(calls.length, 13);
  assert.ok(calls.every(Number.isFinite));
});

test('C07 Iteration calls only the system contract', () => {
  const allowed = new Set(['n', 'b', 'apply']);
  const system = new Proxy(k02(), { get(target, key) { assert.ok(allowed.has(key), String(key)); return target[key]; } });
  finish(new Iteration(system, new ConjugateGradient(), limits));
});

test('C08 a new experiment only has to create its system', () => {
  class K02Experiment extends Experiment { createSystem() { return k02(); } }
  const [sd, cg] = new K02Experiment(limits).createRuns().map(finish);
  assert.equal(sd.system, cg.system);
  close(cg.x, [1, 2], 1e-12);
  assert.throws(() => new Experiment(limits).createRuns(), InvalidSystemError);
});

test('C09 the heat plate replaces the tridiagonal system', () => {
  const [sd, cg] = new HeatExperiment(8, { top: 100, right: 50, bottom: 15, left: 30 }, { tolerance: 1e-9, maxSteps: 4000 })
    .createRuns().map(finish);
  assert.ok(cg.system instanceof HeatPlate);
  const centre = run => [27, 28, 35, 36].reduce((sum, i) => sum + run.x[i], 0) / 4;
  for (const run of [sd, cg]) assert.ok(Math.abs(centre(run) - 48.75) < 1e-5);
  assert.ok(cg.history.length < sd.history.length);
});

test('C10 exported settings reproduce the experiment exactly', () => {
  for (const preset of base().presets) {
    const config = base().with({ seed: 7, preset });
    const file = JSON.stringify(config, null, 2);
    const again = ExperimentConfig.parse(file);
    assert.equal(JSON.stringify(again, null, 2), file);
    assert.equal(again.preset.name, preset.name);
    const [first, second] = [config, again].map(item => new LinearExperiment(item).createRuns().map(finish));
    first.forEach((run, i) => {
      assert.deepEqual(second[i].system.b, run.system.b);
      assert.deepEqual(second[i].x, run.x);
      assert.deepEqual(second[i].history, run.history);
    });
  }
});

test('C11 invalid settings are refused with one code', () => {
  const change = edit => { const data = JSON.parse(text); edit(data); return JSON.stringify(data); };
  const bad = [
    '{', 'null', '[]', '"x"',
    change(d => { d.tolerance = 0; }), change(d => { d.tolerance = '1e-9'; }), change(d => { d.maxSteps = 1.5; }),
    change(d => { d.maxSteps = 100001; }), change(d => { d.sizes = []; }), change(d => { d.sizes = [4097]; }),
    change(d => { d.seed = -1; }), change(d => { d.seed = 4294967296; }), change(d => { d.presets = []; }),
    change(d => { d.presets[0].diagonal = -1; }), change(d => { d.presets[0].solution = 'x'; }),
    change(d => { d.preset = { name: 'khác' }; }), change(d => { delete d.presets; })
  ];
  for (const source of bad) {
    assert.throws(() => ExperimentConfig.parse(source), error => error instanceof InvalidConfigError && error.code === 'INVALID_FILE', source.slice(0, 60));
  }
  for (const edit of [d => { d.seed = 0; }, d => { d.seed = 4294967295; }, d => { d.maxSteps = 100000; }]) ExperimentConfig.parse(change(edit));
});

test('C12 settings cannot be changed after they are read', () => {
  const config = base();
  assert.throws(() => { 'use strict'; config.seed = 1; }, TypeError);
  assert.throws(() => { 'use strict'; config.presets.push({}); }, TypeError);
  assert.equal(config.with({ seed: 1 }).seed, 1);
  assert.equal(config.seed, 42);
});

test('C13 benchmark covers every size with both methods', () => {
  const rows = benchmark(base());
  assert.deepEqual(rows.map(row => row.slice(0, 2)), [16, 32, 64, 128].flatMap(n => [[n, 'SD'], [n, 'CG']]));
  assert.ok(rows.every(row => row[3] <= 1e-9));
});

test('C14 lab failures use the shared error record', () => {
  const record = action => { try { action(); } catch (error) { return errorRecord(error); } };
  const spd = record(() => new SymmetricTridiagonal(3, 1, -1));
  assert.deepEqual(Object.keys(spd).sort(), ['code', 'data', 'kind', 'message', 'recoverable', 'source']);
  assert.equal(spd.code, 'NOT_POSITIVE_DEFINITE');
  assert.equal(record(() => new HeatPlate(1, { top: 0, right: 0, bottom: 0, left: 0 })).code, 'INVALID_INPUT');
  assert.equal(record(() => { throw new Error('x'); }).code, 'INTERNAL');
});
