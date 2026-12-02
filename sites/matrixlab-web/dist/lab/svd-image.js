import { downloadFile } from '../file-download.js';

const $ = id => document.getElementById(id);
const intFmt = new Intl.NumberFormat('vi-VN');
const pctFmt = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });
const foldsImage = new Image();
foldsImage.src = new URL('../assets/svd-sample-folds.png', import.meta.url).href;

const state = {
  sample: 'folds',
  uploadedBitmap: null,
  uploadedName: '',
  resolution: 128,
  squareCrop: false,
  noiseType: 'gaussian',
  noiseLevel: 0,
  noiseSeed: 2026,
  k: 16,
  rows: 128,
  cols: 128,
  channels: 1,
  orig: null,
  noisy: null,
  origNorm: 0,
  noisyRmse: 0,
  svd: null,
  engineReady: false,
  engineFailed: false,
  inFlight: false,
  pendingCompute: false,
  computeToken: 0
};

let worker;
let nextId = 0;
const pending = new Map();

function setSliderFill(slider) {
  const min = Number(slider.min) || 0;
  const max = Number(slider.max) || 100;
  const val = Number(slider.value) || 0;
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  slider.style.setProperty('--f2-pct', `${Math.max(0, Math.min(100, pct))}%`);
}

function showError(message) {
  const banner = $('error-banner');
  if (!message) {
    banner.hidden = true;
    banner.textContent = '';
    return;
  }
  banner.textContent = message;
  banner.hidden = false;
}

function setEngineState(mode, text) {
  const pill = $('engine-pill');
  pill.dataset.state = mode;
  $('engine-status').textContent = text;
  $('retry-engine').hidden = mode !== 'error';
}

function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Extend the longer matrix dimension for RGB, keeping the same range of ranks.
function channelIndex(pixel, channel) {
  const { rows, cols, channels } = state;
  if (channels === 1) return pixel;
  if (cols >= rows) return pixel * 3 + channel;
  const row = Math.floor(pixel / cols);
  return (row * 3 + channel) * cols + pixel % cols;
}

function drawMatrixToCanvas(canvas, matrix) {
  const { rows, cols } = state;
  canvas.width = cols;
  canvas.height = rows;
  const ctx = canvas.getContext('2d');
  const imgData = ctx.createImageData(cols, rows);
  const out = imgData.data;
  for (let i = 0; i < rows * cols; i++) {
    const p = i * 4;
    for (let c = 0; c < 3; c++) out[p + c] = Math.round(matrix[channelIndex(i, c)]);
    out[p + 3] = 255;
  }
  ctx.putImageData(imgData, 0, 0);
}

function generateSampleCanvas(kind, size) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  if (kind === 'folds' && foldsImage.naturalWidth) {
    ctx.drawImage(foldsImage, 0, 0, size, size);
  } else if (kind === 'folds') {
    const bg = ctx.createLinearGradient(0, 0, size, size);
    bg.addColorStop(0, '#f4f5f8');
    bg.addColorStop(1, '#c7cddb');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, size, size);

    ctx.fillStyle = '#252938';
    ctx.fillRect(size * 0.08, size * 0.52, size * 0.34, size * 0.38);

    ctx.fillStyle = '#60667a';
    ctx.beginPath();
    ctx.arc(size * 0.69, size * 0.34, size * 0.21, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(size * 0.69, size * 0.34, size * 0.09, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = '#14161f';
    ctx.lineWidth = Math.max(2, size * 0.035);
    ctx.beginPath();
    ctx.moveTo(size * 0.1, size * 0.16);
    ctx.lineTo(size * 0.45, size * 0.42);
    ctx.stroke();

    ctx.fillStyle = '#161822';
    ctx.font = `700 ${Math.round(size * 0.2)}px sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('SVD', size * 0.68, size * 0.74);

    ctx.strokeStyle = '#3d4254';
    ctx.lineWidth = Math.max(1.5, size * 0.02);
    ctx.strokeRect(size * 0.04, size * 0.04, size * 0.92, size * 0.92);
  } else if (kind === 'portrait') {
    const bg = ctx.createRadialGradient(size * 0.45, size * 0.35, size * 0.06, size * 0.5, size * 0.5, size * 0.72);
    bg.addColorStop(0, '#e9ecf2');
    bg.addColorStop(1, '#585d6b');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, size, size);

    // Shoulders
    ctx.fillStyle = '#232632';
    ctx.beginPath();
    ctx.ellipse(size * 0.5, size * 0.96, size * 0.36, size * 0.26, 0, Math.PI, 0);
    ctx.fill();

    // Scarf stripes
    ctx.fillStyle = '#d8dce6';
    for (let i = -2; i <= 2; i++) {
      ctx.fillRect(size * (0.34 + i * 0.06), size * 0.76, size * 0.028, size * 0.22);
    }

    // Face
    const face = ctx.createRadialGradient(size * 0.46, size * 0.43, size * 0.04, size * 0.5, size * 0.47, size * 0.24);
    face.addColorStop(0, '#f6f6f8');
    face.addColorStop(1, '#9ca2b0');
    ctx.fillStyle = face;
    ctx.beginPath();
    ctx.ellipse(size * 0.5, size * 0.48, size * 0.2, size * 0.24, 0, 0, Math.PI * 2);
    ctx.fill();

    // Hat
    ctx.fillStyle = '#1b1d26';
    ctx.fillRect(size * 0.24, size * 0.29, size * 0.52, size * 0.055);
    ctx.fillRect(size * 0.33, size * 0.12, size * 0.34, size * 0.18);

    // Glasses + smile
    ctx.strokeStyle = '#14161e';
    ctx.lineWidth = Math.max(1.5, size * 0.024);
    ctx.strokeRect(size * 0.36, size * 0.42, size * 0.11, size * 0.08);
    ctx.strokeRect(size * 0.53, size * 0.42, size * 0.11, size * 0.08);
    ctx.beginPath();
    ctx.moveTo(size * 0.47, size * 0.46);
    ctx.lineTo(size * 0.53, size * 0.46);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(size * 0.5, size * 0.57, size * 0.07, 0.15 * Math.PI, 0.85 * Math.PI);
    ctx.stroke();
  } else {
    // Grid & waves
    const img = ctx.createImageData(size, size);
    const d = img.data;
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const nx = x / size;
        const ny = y / size;
        const wave = 115 + 65 * Math.sin(nx * Math.PI * 6) * Math.cos(ny * Math.PI * 6);
        const checker = ((Math.floor(nx * 8) + Math.floor(ny * 8)) % 2 === 0) ? 28 : -28;
        const ring = Math.hypot(nx - 0.5, ny - 0.5) < 0.24 ? 42 : 0;
        const v = Math.max(0, Math.min(255, Math.round(wave + checker + ring)));
        const idx = (y * size + x) * 4;
        d[idx] = d[idx + 1] = d[idx + 2] = v;
        d[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }
  return canvas;
}

function extractImageFromSource() {
  const target = state.resolution;
  const off = document.createElement('canvas');
  const ctx = off.getContext('2d');

  if (state.uploadedBitmap) {
    const bmp = state.uploadedBitmap;
    if (state.squareCrop) {
      const side = Math.min(bmp.width, bmp.height);
      const sx = Math.floor((bmp.width - side) / 2);
      const sy = Math.floor((bmp.height - side) / 2);
      off.width = target;
      off.height = target;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, target, target);
      ctx.drawImage(bmp, sx, sy, side, side, 0, 0, target, target);
    } else {
      const longest = Math.max(bmp.width, bmp.height);
      const cols = Math.max(8, Math.round((bmp.width / longest) * target));
      const rows = Math.max(8, Math.round((bmp.height / longest) * target));
      off.width = cols;
      off.height = rows;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, cols, rows);
      ctx.drawImage(bmp, 0, 0, cols, rows);
    }
  } else {
    const sampleCanvas = generateSampleCanvas(state.sample, target);
    off.width = sampleCanvas.width;
    off.height = sampleCanvas.height;
    ctx.drawImage(sampleCanvas, 0, 0);
  }

  state.rows = off.height;
  state.cols = off.width;
  const rgba = ctx.getImageData(0, 0, off.width, off.height).data;
  const totalPixels = state.rows * state.cols;
  state.channels = 1;
  for (let p = 0; p < rgba.length; p += 4) {
    if (rgba[p] !== rgba[p + 1] || rgba[p] !== rgba[p + 2]) {
      state.channels = 3;
      break;
    }
  }
  const matrix = new Float64Array(totalPixels * state.channels);
  let sumSq = 0;
  for (let i = 0; i < totalPixels; i++) {
    for (let c = 0; c < state.channels; c++) {
      const value = rgba[i * 4 + c];
      matrix[channelIndex(i, c)] = value;
      sumSq += value * value;
    }
  }
  state.orig = matrix;
  state.origNorm = Math.sqrt(sumSq);

  const kMax = Math.min(state.rows, state.cols);
  if (state.k > kMax) state.k = kMax;
  $('k-slider').max = String(kMax);
  $('k-input').max = String(kMax);
  $('k-slider').value = String(state.k);
  $('k-input').value = String(state.k);
  setSliderFill($('k-slider'));
  $('k-max-btn').textContent = `Tối đa (${kMax})`;

  const dimText = `${state.rows} × ${state.cols}`;
  $('matrix-dim-badge').textContent = dimText;
  const nameTag = state.uploadedBitmap ? `Ảnh “${state.uploadedName}”` : 'Ảnh mẫu';
  const mode = state.channels === 3 ? 'RGB' : 'Thang xám';
  $('source-info').textContent = `${nameTag} · ${dimText} · ${mode} · ${intFmt.format(matrix.length)} giá trị.`;
  $('meta-orig').textContent = `${dimText} · ${intFmt.format(totalPixels)} pixel · ${mode}`;
  drawMatrixToCanvas($('canvas-original'), state.orig);
}

function buildNoisyMatrix() {
  const n = state.orig.length;
  const noisy = new Float64Array(n);
  const level = state.noiseLevel;
  $('reroll-noise').disabled = level === 0;
  document.querySelectorAll('[data-noise]').forEach(btn => {
    btn.setAttribute('aria-pressed', String(Number(btn.dataset.noise) === level));
  });

  if (level <= 0) {
    noisy.set(state.orig);
    state.noisy = noisy;
    state.noisyRmse = 0;
    $('noise-callout').textContent = 'Đang ở chế độ thử nén thuần túy (không thêm nhiễu). Kéo mức nhiễu > 0 để thử nghiệm lọc nhiễu.';
    $('noise-callout').className = 'f2-callout';
    $('badge-noisy').textContent = 'Không nhiễu';
    $('meta-noisy').textContent = 'Bằng ảnh gốc (bỏ qua bước thêm nhiễu)';
    drawMatrixToCanvas($('canvas-noisy'), state.noisy);
    return;
  }

  const rng = mulberry32(state.noiseSeed);
  let sumSqErr = 0;
  if (state.noiseType === 'gaussian') {
    for (let i = 0; i < n; i += 2) {
      const u1 = Math.max(1e-12, rng());
      const u2 = rng();
      const mag = level * Math.sqrt(-2.0 * Math.log(u1));
      const z0 = mag * Math.cos(2.0 * Math.PI * u2);
      const z1 = mag * Math.sin(2.0 * Math.PI * u2);
      const v0 = Math.max(0, Math.min(255, state.orig[i] + z0));
      noisy[i] = v0;
      const d0 = v0 - state.orig[i];
      sumSqErr += d0 * d0;
      if (i + 1 < n) {
        const v1 = Math.max(0, Math.min(255, state.orig[i + 1] + z1));
        noisy[i + 1] = v1;
        const d1 = v1 - state.orig[i + 1];
        sumSqErr += d1 * d1;
      }
    }
    $('badge-noisy').textContent = `Gaussian σ = ${level}`;
  } else {
    const prob = level / 200; // 0..40%
    for (let pixel = 0; pixel < state.rows * state.cols; pixel++) {
      const r = rng();
      for (let c = 0; c < state.channels; c++) {
        const i = channelIndex(pixel, c);
        const v = r < prob / 2 ? 0 : (r < prob ? 255 : state.orig[i]);
        noisy[i] = v;
        const d = v - state.orig[i];
        sumSqErr += d * d;
      }
    }
    const pctText = pctFmt.format(prob * 100);
    $('badge-noisy').textContent = `Muối tiêu ${pctText}%`;
  }

  state.noisy = noisy;
  state.noisyRmse = Math.sqrt(sumSqErr / n);
  const relNoisy = state.origNorm > 0 ? (Math.sqrt(sumSqErr) / state.origNorm) * 100 : 0;
  $('noise-callout').textContent = `Đã thêm nhiễu làm mốc đầu vào SVD (RMSE ban đầu = ${state.noisyRmse.toFixed(2)} · sai số ${pctFmt.format(relNoisy)}% so với ảnh gốc).`;
  $('noise-callout').className = 'f2-callout warning';
  $('meta-noisy').textContent = `RMSE so với gốc: ${state.noisyRmse.toFixed(2)} / 255 (${pctFmt.format(relNoisy)}%)`;
  drawMatrixToCanvas($('canvas-noisy'), state.noisy);
}

function precomputeDiagnostics(result) {
  const { rows, cols, kMax, u, s, vh } = result;
  const uFlat = new Float64Array(rows * kMax);
  for (let i = 0; i < rows; i++) {
    for (let t = 0; t < kMax; t++) {
      uFlat[i * kMax + t] = u[i][t];
    }
  }
  const vhFlat = new Float64Array(kMax * cols);
  for (let t = 0; t < kMax; t++) {
    for (let j = 0; j < cols; j++) {
      vhFlat[t * cols + j] = vh[t][j];
    }
  }
  const sArr = Float64Array.from(s);

  const prefixEnergy = new Float64Array(kMax);
  let energyAcc = 0;
  for (let t = 0; t < kMax; t++) {
    energyAcc += sArr[t] * sArr[t];
    prefixEnergy[t] = energyAcc;
  }
  const totalEnergy = energyAcc || 1;

  // Compute exact RMSE vs original for k = 1..kMax in a single progressive rank-1 sweep
  const acc = new Float64Array(rows * cols);
  const rmseCurve = new Float64Array(kMax);
  const orig = state.orig;
  const totalPixels = rows * cols;
  let bestK = 1;
  let bestRmse = Infinity;

  for (let t = 0; t < kMax; t++) {
    const sv = sArr[t];
    let sumSq = 0;
    for (let i = 0; i < rows; i++) {
      const uVal = sv * uFlat[i * kMax + t];
      const rowOffset = i * cols;
      const vhOffset = t * cols;
      for (let j = 0; j < cols; j++) {
        const idx = rowOffset + j;
        const val = acc[idx] + uVal * vhFlat[vhOffset + j];
        acc[idx] = val;
        const clamped = val < 0 ? 0 : (val > 255 ? 255 : val);
        const diff = clamped - orig[idx];
        sumSq += diff * diff;
      }
    }
    const rmse = Math.sqrt(sumSq / totalPixels);
    rmseCurve[t] = rmse;
    if (rmse < bestRmse) {
      bestRmse = rmse;
      bestK = t + 1;
    }
  }

  return {
    ...result,
    uFlat,
    sArr,
    vhFlat,
    prefixEnergy,
    totalEnergy,
    rmseCurve,
    bestK,
    bestRmse
  };
}

function updateWipe() {
  if ($('wipe-view').hidden || !state.svd) return;
  const label = $('wipe-source').value === 'original' ? 'Ảnh gốc' : 'Ảnh có nhiễu';
  const before = $('canvas-' + $('wipe-source').value);
  const after = $('canvas-reconstructed');
  for (const [target, source] of [[$('wipe-layer'), before], [$('wipe-base'), after]]) {
    target.width = source.width;
    target.height = source.height;
    target.getContext('2d').drawImage(source, 0, 0);
  }
  $('wipe-view').style.setProperty('--wipe-ratio', String(before.width / before.height));
  $('wipe-before-label').textContent = label;
  const range = $('wipe-range');
  range.setAttribute('aria-valuetext', range.value + '% ' + label + ', ' + (100 - Number(range.value)) + '% ảnh tái tạo');
  $('wipe-status').hidden = true;
  range.disabled = false;
}

function invalidateComparison() {
  state.svd = null;
  $('download-recon').disabled = true;
  $('download-compare').disabled = true;
  $('k-best-btn').hidden = true;
  $('wipe-range').disabled = true;
  $('wipe-status').textContent = 'Đang chờ ảnh tái tạo…';
  $('wipe-status').hidden = false;
}

function renderReconstruction() {
  const svd = state.svd;
  if (!svd) return;
  const { rows, cols, kMax, uFlat, sArr, vhFlat, ms, denoiseMs, numericalRank, prefixEnergy, totalEnergy, bestK } = svd;
  const k = Math.max(1, Math.min(kMax, state.k));
  state.k = k;

  const t0 = performance.now();
  const totalPixels = rows * cols;
  const recon = new Float64Array(totalPixels);
  let sqOrig = 0;
  let sqNoisy = 0;

  for (let i = 0; i < rows; i++) {
    const rowOff = i * cols;
    const uRow = i * kMax;
    for (let j = 0; j < cols; j++) {
      let sum = 0;
      for (let t = 0; t < k; t++) {
        sum += uFlat[uRow + t] * sArr[t] * vhFlat[t * cols + j];
      }
      const clamped = sum < 0 ? 0 : (sum > 255 ? 255 : sum);
      const idx = rowOff + j;
      recon[idx] = clamped;
      const dOrig = clamped - state.orig[idx];
      sqOrig += dOrig * dOrig;
      const dNoisy = clamped - state.noisy[idx];
      sqNoisy += dNoisy * dNoisy;
    }
  }
  const reconMs = performance.now() - t0;

  drawMatrixToCanvas($('canvas-reconstructed'), recon);
  $('download-recon').disabled = false;
  $('download-compare').disabled = false;
  updateWipe();

  const rmseOrig = Math.sqrt(sqOrig / totalPixels);
  const relErrPct = state.origNorm > 0 ? (Math.sqrt(sqOrig) / state.origNorm) * 100 : 0;
  const psnr = rmseOrig > 1e-9 ? 20 * Math.log10(255 / rmseOrig) : Infinity;

  const storedValues = k * (rows + cols + 1);
  const storagePct = (storedValues / totalPixels) * 100;
  const energyPct = (prefixEnergy[k - 1] / totalEnergy) * 100;

  $('k-badge').textContent = `k = ${k} / ${kMax}`;
  $('badge-recon').textContent = `SVD Jacobi · k = ${k}`;
  $('meta-recon').textContent = `Giữ ${k} / ${kMax} thành phần · Năng lượng ${pctFmt.format(energyPct)}%`;

  const filterTime = denoiseMs ? `Lọc theo nhóm: <strong>${denoiseMs.toFixed(1)} ms</strong> · ` : '';
  $('kpi-time').textContent = `${(ms + (denoiseMs || 0)).toFixed(1)} ms`;
  $('kpi-time-sub').innerHTML = `${filterTime}SVD Jacobi: <strong>${ms.toFixed(1)} ms</strong> · Dựng lại bậc ${k}: <strong>${reconMs.toFixed(2)} ms</strong>`;

  $('kpi-error').textContent = `${pctFmt.format(relErrPct)}%`;
  const psnrText = Number.isFinite(psnr) ? `${psnr.toFixed(1)} dB` : '∞ dB';
  let errorSub = `RMSE: <strong>${rmseOrig.toFixed(2)}</strong> / 255 · PSNR: <strong>${psnrText}</strong>`;
  if (state.noiseLevel > 0 && state.noisyRmse > 0) {
    const gain = ((state.noisyRmse - rmseOrig) / state.noisyRmse) * 100;
    const rmseNoisy = Math.sqrt(sqNoisy / totalPixels);
    if (gain > 0) {
      errorSub += `<br><strong>Giảm ${pctFmt.format(gain)}% RMSE nhiễu</strong> (đầu vào nhiễu: ${state.noisyRmse.toFixed(2)} · lệch khỏi nhiễu: ${rmseNoisy.toFixed(2)})`;
    } else {
      errorSub += `<br>Đầu vào nhiễu có RMSE ${state.noisyRmse.toFixed(2)} (thử k = ${bestK} để giảm sai số)`;
    }
  }
  $('kpi-error-sub').innerHTML = errorSub;

  $('kpi-storage').textContent = `${intFmt.format(storedValues)} / ${intFmt.format(totalPixels)}`;
  const uCount = k * rows;
  const vCount = k * cols;
  $('kpi-storage-sub').innerHTML =
    `Khoảng <strong>${pctFmt.format(storagePct)}%</strong> số giá trị gốc (${intFmt.format(uCount)} + ${intFmt.format(k)} + ${intFmt.format(vCount)}). ` +
    `Con số này đo lượng dữ liệu biểu diễn; dung lượng tệp thực tế còn tùy cách lưu.`;

  $('kpi-energy').textContent = `${pctFmt.format(energyPct)}%`;
  $('kpi-energy-sub').innerHTML = `σ₁ = <strong>${sArr[0].toFixed(1)}</strong> · σ<sub>${k}</sub> = <strong>${sArr[k - 1].toFixed(2)}</strong> · Hạng số = <strong>${numericalRank}</strong>`;

  // Update k quick chip highlight & optimal k button
  document.querySelectorAll('[data-k]').forEach(btn => {
    const targetK = Number(btn.dataset.k);
    btn.disabled = targetK > kMax;
    btn.setAttribute('aria-pressed', String(targetK === k));
  });
  $('k-max-btn').setAttribute('aria-pressed', String(k === kMax));
  const bestBtn = $('k-best-btn');
  if (state.noiseLevel > 0) {
    bestBtn.hidden = false;
    bestBtn.textContent = `Chọn k tối ưu (${bestK})`;
    bestBtn.setAttribute('aria-pressed', String(k === bestK));
  } else {
    bestBtn.hidden = true;
  }

  // Trade-off callout
  const callout = $('tradeoff-callout');
  if (state.noiseLevel > 0) {
    if (rmseOrig > state.noisyRmse + 0.01) {
      callout.textContent = `Ở k = ${k}, ảnh tái tạo xa ảnh gốc hơn đầu vào nhiễu (RMSE ${rmseOrig.toFixed(2)} so với ${state.noisyRmse.toFixed(2)}). Thử k = ${bestK}.`;
      callout.className = 'f2-callout warning';
    } else if (k < Math.max(4, Math.floor(bestK * 0.6))) {
      callout.textContent = `k = ${k} đang rất thấp: nhiễu được lọc mạnh nhưng nét ảnh bị mờ đáng kể. Thử kéo lên gần k = ${bestK}.`;
      callout.className = 'f2-callout warning';
    } else if (Math.abs(k - bestK) <= Math.max(3, Math.round(kMax * 0.05))) {
      callout.textContent = `Gần k = ${bestK}, nơi có RMSE thấp nhất cho ảnh thử này. Ảnh tái tạo: ${rmseOrig.toFixed(2)} · đầu vào nhiễu: ${state.noisyRmse.toFixed(2)}.`;
      callout.className = 'f2-callout success';
    } else {
      callout.textContent = `k = ${k} khác điểm có RMSE thấp nhất (${bestK}): RMSE ở k này là ${rmseOrig.toFixed(2)}. Dùng vạch so sánh để xem chi tiết thay đổi.`;
      callout.className = 'f2-callout warning';
    }
  } else {
    if (k <= Math.max(6, Math.round(kMax * 0.08))) {
      callout.textContent = `Nén rất mạnh (chỉ ${pctFmt.format(storagePct)}% số giá trị), thấy rõ xấp xỉ hạng thấp nhưng mất các chi tiết cạnh sắc nét.`;
      callout.className = 'f2-callout';
    } else if (k <= Math.round(kMax * 0.35)) {
      callout.textContent = `Ở k = ${k}, cần ${pctFmt.format(storagePct)}% số giá trị biểu diễn. Vệt hoặc mờ trong ảnh là sai số xấp xỉ khi nén.`;
      callout.className = 'f2-callout success';
    } else {
      callout.textContent = `k cao (${k}/${kMax}): ảnh tái tạo rất sát ảnh gốc, tỉ lệ nén giảm còn ${pctFmt.format(storagePct)}% dữ liệu biểu diễn.`;
      callout.className = 'f2-callout';
    }
  }

  drawCharts();
}

function chartColors() {
  const s = getComputedStyle(document.documentElement);
  return {
    bg: s.getPropertyValue('--f2-bg-2').trim(),
    grid: s.getPropertyValue('--f2-chart-grid').trim(),
    fg: s.getPropertyValue('--f2-fg-2').trim(),
    muted: s.getPropertyValue('--f2-fg-3').trim(),
    curve: s.getPropertyValue('--f2-chart-curve').trim(),
    opt: s.getPropertyValue('--f2-chart-opt').trim(),
    cur: s.getPropertyValue('--f2-chart-cur').trim()
  };
}

function drawCharts() {
  const svd = state.svd;
  if (!svd) return;
  const c = chartColors();
  drawErrorCurve(c, svd);
  drawSpectrumChart(c, svd);
}

function drawErrorCurve(c, svd) {
  const canvas = $('error-chart');
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  const pad = { left: 52, right: 16, top: 24, bottom: 30 };
  const pw = w - pad.left - pad.right;
  const ph = h - pad.top - pad.bottom;

  ctx.fillStyle = c.bg;
  ctx.fillRect(0, 0, w, h);

  const values = svd.rmseCurve;
  const kMax = values.length;
  const maxY = Math.max(1, ...values) * 1.05;

  ctx.font = '12px "Segoe UI", "Nunito Sans", sans-serif';
  for (let t = 0; t <= 4; t++) {
    const y = pad.top + (ph * t) / 4;
    const labelVal = maxY * (1 - t / 4);
    ctx.strokeStyle = c.grid;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = c.muted;
    ctx.textAlign = 'right';
    ctx.fillText(labelVal.toFixed(1), pad.left - 6, y + 4);
  }

  ctx.textAlign = 'left';
  ctx.fillStyle = c.fg;
  ctx.fillText('RMSE so với ảnh gốc', pad.left, 14);
  ctx.textAlign = 'center';
  ctx.fillStyle = c.muted;
  ctx.fillText(`k = 1 … ${kMax}`, pad.left + pw / 2, h - 7);

  // Curve
  ctx.strokeStyle = c.curve;
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  for (let i = 0; i < kMax; i++) {
    const x = pad.left + (pw * i) / Math.max(1, kMax - 1);
    const y = pad.top + ph * (1 - values[i] / maxY);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();

  // Optimal k marker (when noise > 0)
  if (state.noiseLevel > 0) {
    const ox = pad.left + (pw * (svd.bestK - 1)) / Math.max(1, kMax - 1);
    const oy = pad.top + ph * (1 - values[svd.bestK - 1] / maxY);
    ctx.strokeStyle = c.opt;
    ctx.lineWidth = 1.4;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(ox, pad.top);
    ctx.lineTo(ox, pad.top + ph);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = c.opt;
    ctx.beginPath();
    ctx.arc(ox, oy, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.textAlign = ox > w * 0.72 ? 'right' : 'left';
    ctx.fillText(`k*=${svd.bestK}`, ox + (ox > w * 0.72 ? -7 : 7), Math.max(pad.top + 12, oy - 7));
  }

  // Current k marker
  const cx = pad.left + (pw * (state.k - 1)) / Math.max(1, kMax - 1);
  const cy = pad.top + ph * (1 - values[state.k - 1] / maxY);
  ctx.strokeStyle = c.cur;
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(cx, pad.top);
  ctx.lineTo(cx, pad.top + ph);
  ctx.stroke();
  ctx.fillStyle = c.cur;
  ctx.beginPath();
  ctx.arc(cx, cy, 5, 0, Math.PI * 2);
  ctx.fill();
}

function drawSpectrumChart(c, svd) {
  const canvas = $('spectrum-chart');
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  const pad = { left: 52, right: 16, top: 24, bottom: 30 };
  const pw = w - pad.left - pad.right;
  const ph = h - pad.top - pad.bottom;

  ctx.fillStyle = c.bg;
  ctx.fillRect(0, 0, w, h);

  const s = svd.sArr;
  const kMax = s.length;
  const logs = Array.from(s, v => Math.log10(Math.max(1e-6, v)));
  const minY = Math.floor(Math.min(...logs));
  const maxY = Math.ceil(Math.max(minY + 1, ...logs));

  ctx.font = '12px "Segoe UI", "Nunito Sans", sans-serif';
  for (let t = 0; t <= 4; t++) {
    const y = pad.top + (ph * t) / 4;
    const val = maxY - ((maxY - minY) * t) / 4;
    ctx.strokeStyle = c.grid;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = c.muted;
    ctx.textAlign = 'right';
    ctx.fillText(val.toFixed(1), pad.left - 6, y + 4);
  }

  ctx.textAlign = 'left';
  ctx.fillStyle = c.fg;
  ctx.fillText('log₁₀(σᵢ)', pad.left, 14);
  ctx.textAlign = 'center';
  ctx.fillStyle = c.muted;
  ctx.fillText(`Chỉ số kỳ dị i = 1 … ${kMax}`, pad.left + pw / 2, h - 7);

  ctx.strokeStyle = c.curve;
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  for (let i = 0; i < kMax; i++) {
    const x = pad.left + (pw * i) / Math.max(1, kMax - 1);
    const y = pad.top + ph * ((maxY - logs[i]) / (maxY - minY));
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();

  const cx = pad.left + (pw * (state.k - 1)) / Math.max(1, kMax - 1);
  const cy = pad.top + ph * ((maxY - logs[state.k - 1]) / (maxY - minY));
  ctx.strokeStyle = c.cur;
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(cx, pad.top);
  ctx.lineTo(cx, pad.top + ph);
  ctx.stroke();
  ctx.fillStyle = c.cur;
  ctx.beginPath();
  ctx.arc(cx, cy, 5, 0, Math.PI * 2);
  ctx.fill();
}

function requestSvd(rows, cols, noisy, gaussianSigma) {
  if (!state.engineReady) {
    return Promise.reject(new Error('Bộ tính SVD Jacobi chưa sẵn sàng.'));
  }
  const id = ++nextId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({
      id,
      action: 'svd_image',
      payload: {
        rows,
        cols,
        channels: state.channels,
        gaussianSigma,
        data: Array.from(noisy)
      }
    });
  });
}

async function computeSvdForCurrentInput() {
  if (!state.engineReady) return;
  if (state.inFlight) {
    state.pendingCompute = true;
    return;
  }
  state.inFlight = true;
  state.pendingCompute = false;
  const token = ++state.computeToken;
  const gaussianSigma = state.noiseType === 'gaussian' ? state.noiseLevel : 0;
  showError('');
  $('svd-busy').hidden = false;
  const busyMessage = gaussianSigma ? 'Đang lọc Gaussian theo nhóm SVD…' : 'Đang chạy SVD Jacobi…';
  $('svd-busy').textContent = busyMessage;
  setEngineState('busy', busyMessage);

  try {
    const result = await requestSvd(state.rows, state.cols, state.noisy, gaussianSigma);
    if (token === state.computeToken && !state.pendingCompute) {
      state.svd = precomputeDiagnostics(result);
      renderReconstruction();
    }
  } catch (err) {
    const message = err.message || 'Không thể chạy SVD Jacobi cho ảnh này.';
    $('wipe-status').textContent = message;
    showError(message);
  } finally {
    state.inFlight = false;
    $('svd-busy').hidden = true;
    if (state.engineReady) {
      setEngineState('ready', 'SVD Jacobi sẵn sàng');
    }
    if (state.pendingCompute) {
      computeSvdForCurrentInput();
    }
  }
}

function refreshImageAndCompute({ rebuildImage = true, rebuildNoise = true } = {}) {
  clearTimeout(noiseDebounce);
  invalidateComparison();
  state.computeToken++;
  if (rebuildImage) extractImageFromSource();
  if (rebuildNoise) buildNoisyMatrix();
  computeSvdForCurrentInput();
}

function bootWorker() {
  state.engineReady = false;
  state.engineFailed = false;
  setEngineState('loading', 'Đang tải Python & SVD Jacobi…');

  worker = new Worker('../worker.js?v=svd-image-patches-1', { type: 'module' });
  worker.onmessage = ({ data }) => {
    if (data.type === 'status') {
      setEngineState('loading', data.text);
    } else if (data.type === 'ready') {
      state.engineReady = true;
      setEngineState('ready', 'SVD Jacobi sẵn sàng');
      computeSvdForCurrentInput();
    } else if (data.type === 'init-error') {
      state.engineFailed = true;
      setEngineState('error', 'Không tải được Python/NumPy');
      showError(data.error || 'Không tải được bộ tính toán Python. Kiểm tra kết nối Internet rồi nhấn Thử lại.');
    } else if (data.type === 'result' || data.type === 'error') {
      const item = pending.get(data.id);
      if (item) {
        pending.delete(data.id);
        if (data.type === 'result') item.resolve(data.result);
        else item.reject(new Error(data.error));
      }
    }
  };
  worker.onerror = () => {
    state.engineFailed = true;
    state.engineReady = false;
    setEngineState('error', 'Bộ tính toán gặp lỗi');
    showError('Không khởi chạy được Web Worker tính SVD. Kiểm tra kết nối mạng rồi nhấn Thử lại.');
    for (const item of pending.values()) item.reject(new Error('Worker gặp sự cố.'));
    pending.clear();
  };
}

function setK(newK) {
  const kMax = Math.min(state.rows, state.cols);
  const clamped = Math.max(1, Math.min(kMax, Math.round(Number(newK) || 1)));
  state.k = clamped;
  $('k-slider').value = String(clamped);
  $('k-input').value = String(clamped);
  setSliderFill($('k-slider'));
  if (state.svd) {
    renderReconstruction();
  } else {
    $('k-badge').textContent = `k = ${clamped} / ${kMax}`;
    $('badge-recon').textContent = `SVD Jacobi · k = ${clamped}`;
  }
}

let noiseDebounce;
function setNoiseLevel(newLevel, immediate = false) {
  const clamped = Math.max(0, Math.min(80, Math.round(Number(newLevel) || 0)));
  state.noiseLevel = clamped;
  $('noise-slider').value = String(clamped);
  $('noise-input').value = String(clamped);
  setSliderFill($('noise-slider'));
  invalidateComparison();
  state.computeToken++;
  buildNoisyMatrix();
  clearTimeout(noiseDebounce);
  if (immediate) {
    computeSvdForCurrentInput();
  } else {
    noiseDebounce = setTimeout(() => computeSvdForCurrentInput(), 160);
  }
}

async function handleImageFile(file) {
  if (!file) return;
  showError('');
  try {
    const bitmap = await createImageBitmap(file);
    state.uploadedBitmap?.close();
    state.uploadedBitmap = bitmap;
    state.uploadedName = file.name;
    document.querySelectorAll('[data-sample]').forEach(btn => btn.setAttribute('aria-pressed', 'false'));
    refreshImageAndCompute({ rebuildImage: true, rebuildNoise: true });
  } catch {
    showError('Không đọc được tệp ảnh. Hãy chọn ảnh PNG, JPG hoặc WebP hợp lệ.');
  }
}

function bindEvents() {
  const range = $('wipe-range');
  range.addEventListener('input', () => {
    $('wipe-view').style.setProperty('--split', range.value + '%');
    const label = $('wipe-before-label').textContent;
    range.setAttribute('aria-valuetext', range.value + '% ' + label + ', ' + (100 - Number(range.value)) + '% ảnh tái tạo');
  });
  $('wipe-source').addEventListener('change', updateWipe);
  for (const mode of ['grid', 'wipe']) {
    $('compare-' + mode).addEventListener('click', () => {
      const showWipe = mode === 'wipe';
      $('compare-grid').setAttribute('aria-pressed', String(!showWipe));
      $('compare-wipe').setAttribute('aria-pressed', String(showWipe));
      $('compare-triptych').hidden = showWipe;
      $('wipe-view').hidden = !showWipe;
      $('wipe-source-label').hidden = !showWipe;
      if (showWipe) updateWipe();
    });
  }
  const dropzone = $('dropzone');
  const fileInput = $('image-file');

  fileInput.addEventListener('change', () => {
    if (fileInput.files?.[0]) handleImageFile(fileInput.files[0]);
    fileInput.value = '';
  });

  dropzone.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fileInput.click();
    }
  });
  dropzone.addEventListener('dragover', e => {
    e.preventDefault();
    dropzone.classList.add('drag-over');
  });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('drag-over'));
  dropzone.addEventListener('drop', e => {
    e.preventDefault();
    dropzone.classList.remove('drag-over');
    const file = e.dataTransfer?.files?.[0];
    if (file) handleImageFile(file);
  });

  document.querySelectorAll('[data-sample]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.uploadedBitmap?.close();
      state.uploadedBitmap = null;
      state.uploadedName = '';
      state.sample = btn.dataset.sample;
      document.querySelectorAll('[data-sample]').forEach(other => {
        other.setAttribute('aria-pressed', String(other === btn));
      });
      refreshImageAndCompute({ rebuildImage: true, rebuildNoise: true });
    });
  });

  $('resolution').addEventListener('change', e => {
    state.resolution = Number(e.target.value);
    refreshImageAndCompute({ rebuildImage: true, rebuildNoise: true });
  });

  $('square-crop').addEventListener('change', e => {
    state.squareCrop = e.target.checked;
    refreshImageAndCompute({ rebuildImage: true, rebuildNoise: true });
  });

  $('noise-type').addEventListener('change', e => {
    state.noiseType = e.target.value;
    if (state.noiseLevel > 0) {
      refreshImageAndCompute({ rebuildImage: false, rebuildNoise: true });
    }
  });

  $('noise-slider').addEventListener('input', e => setNoiseLevel(e.target.value, false));
  $('noise-slider').addEventListener('change', e => setNoiseLevel(e.target.value, true));
  $('noise-input').addEventListener('change', e => setNoiseLevel(e.target.value, true));
  document.querySelectorAll('[data-noise]').forEach(btn => {
    btn.addEventListener('click', () => setNoiseLevel(btn.dataset.noise, true));
  });
  $('reroll-noise').addEventListener('click', () => {
    state.noiseSeed = (state.noiseSeed + 7919) >>> 0;
    refreshImageAndCompute({ rebuildImage: false, rebuildNoise: true });
  });

  $('k-slider').addEventListener('input', e => setK(e.target.value));
  $('k-input').addEventListener('change', e => setK(e.target.value));
  document.querySelectorAll('[data-k]').forEach(btn => {
    btn.addEventListener('click', () => setK(btn.dataset.k));
  });
  $('k-max-btn').addEventListener('click', () => setK(Math.min(state.rows, state.cols)));
  $('k-best-btn').addEventListener('click', () => {
    if (state.svd) setK(state.svd.bestK);
  });

  $('pixelated-toggle').addEventListener('change', e => {
    document.querySelectorAll('[data-frame]').forEach(el => {
      el.classList.toggle('pixelated', e.target.checked);
    });
  });

  $('download-recon').addEventListener('click', () => {
    $('canvas-reconstructed').toBlob(blob => {
      if (blob) downloadFile(blob, `svd-tai-tao-k${state.k}.png`);
    });
  });

  $('download-compare').addEventListener('click', () => {
    const gap = 16;
    const pad = 20;
    const headerH = 38;
    const footerH = 44;
    const tileW = Math.max(160, state.cols * 2);
    const tileH = Math.round((tileW * state.rows) / state.cols);
    const out = document.createElement('canvas');
    out.width = pad * 2 + tileW * 3 + gap * 2;
    out.height = pad * 2 + headerH + tileH + footerH;
    const ctx = out.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, out.width, out.height);
    ctx.fillStyle = '#242424';
    ctx.font = '600 16px sans-serif';
    ctx.fillText(`MatrixLab · Nén ảnh & giảm nhiễu SVD Jacobi (k = ${state.k}/${Math.min(state.rows, state.cols)})`, pad, pad + 18);

    const panels = [
      { title: '1. Ảnh gốc', canvas: $('canvas-original') },
      { title: '2. Ảnh có nhiễu', canvas: $('canvas-noisy') },
      { title: `3. Ảnh tái tạo (k=${state.k})`, canvas: $('canvas-reconstructed') }
    ];
    ctx.imageSmoothingEnabled = !$('pixelated-toggle').checked;
    panels.forEach((p, idx) => {
      const x = pad + idx * (tileW + gap);
      const y = pad + headerH;
      ctx.drawImage(p.canvas, x, y, tileW, tileH);
      ctx.strokeStyle = '#d1d1d1';
      ctx.strokeRect(x, y, tileW, tileH);
      ctx.fillStyle = '#242424';
      ctx.font = '600 13px sans-serif';
      ctx.fillText(p.title, x, y + tileH + 20);
    });
    out.toBlob(blob => {
      if (blob) downloadFile(blob, `svd-so-sanh-k${state.k}.png`);
    });
  });

  const pickKFromChart = (canvas, clientX) => {
    if (!state.svd) return;
    const rect = canvas.getBoundingClientRect();
    const x = ((clientX - rect.left) / rect.width) * canvas.width;
    const left = 52;
    const right = canvas.width - 16;
    const t = Math.max(0, Math.min(1, (x - left) / (right - left)));
    const kMax = state.svd.kMax;
    setK(Math.round(1 + t * (kMax - 1)));
  };

  for (const id of ['error-chart', 'spectrum-chart']) {
    const cv = $(id);
    cv.addEventListener('click', e => pickKFromChart(cv, e.clientX));
  }

  $('retry-engine').addEventListener('click', () => {
    worker?.terminate();
    bootWorker();
  });

  document.addEventListener('matrixlab:themechange', drawCharts);
}

// Init
await foldsImage.decode().catch(() => {});
setSliderFill($('noise-slider'));
setSliderFill($('k-slider'));
extractImageFromSource();
buildNoisyMatrix();
bindEvents();
bootWorker();
