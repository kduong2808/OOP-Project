// Editor for a solver written by the user. The code only runs in the calculation worker.
const MAX_SOURCE = 20_000;
const field = id => document.getElementById(id);

export function setupCustomSolver({changed, showError, clearError, confirm, download}) {
  const code = field('custom-code');
  const sample = field('custom-sample');
  const cache = new Map();

  async function loadSample(name) {
    if (!cache.has(name)) {
      const response = await fetch(`python/samples/${name}.py?v=custom-solver`);
      if (!response.ok) throw new Error('Không tải được mã mẫu. Kiểm tra kết nối mạng rồi thử lại.');
      cache.set(name, (await response.text()).replaceAll('\r\n', '\n'));
    }
    return cache.get(name);
  }

  const edited = () => code.value.trim() && ![...cache.values()].includes(code.value);

  async function replace(text) {
    if (edited() && !await confirm('Thay mã đang viết bằng mã mới?')) return;
    code.value = text;
    clearError();
    changed();
  }

  field('custom-load').addEventListener('click', async () => {
    try {
      await replace(await loadSample(sample.value));
    } catch (error) {
      showError(error.message);
    }
  });
  field('custom-open').addEventListener('click', () => field('custom-file').click());
  field('custom-file').addEventListener('change', async event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    if (file.size > 4 * MAX_SOURCE) {
      showError('Tệp mã nguồn quá lớn.');
      return;
    }
    const text = (await file.text()).replaceAll('\r\n', '\n');
    if (text.length > MAX_SOURCE) showError('Mã nguồn dài quá 20.000 ký tự.');
    else await replace(text);
  });
  field('custom-save').addEventListener('click', () =>
    download(code.value, 'thuat_toan.py', 'text/x-python;charset=utf-8'));
  code.addEventListener('input', changed);

  // Tab indents. Escape first, then Tab, leaves the field for keyboard users.
  let leaving = false;
  code.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      leaving = true;
      return;
    }
    if (event.key === 'Tab' && !event.shiftKey && !leaving) {
      event.preventDefault();
      code.setRangeText('    ', code.selectionStart, code.selectionEnd, 'end');
      changed();
    } else if (event.key === 'Enter' && !event.ctrlKey && !event.metaKey && !event.isComposing) {
      event.preventDefault();
      const line = code.value.slice(0, code.selectionStart).split('\n').at(-1);
      const indent = line.match(/^ */)[0] + (line.trimEnd().endsWith(':') ? '    ' : '');
      code.setRangeText('\n' + indent, code.selectionStart, code.selectionEnd, 'end');
      changed();
    }
    if (event.key !== 'Shift') leaving = false;
  });

  return {
    get source() { return code.value; },
    restore(text) { code.value = text; },
    async start() {
      if (code.value.trim()) return;
      try {
        const text = await loadSample('jacobi');
        if (!code.value.trim()) code.value = text;
      } catch { /* The sample can still be loaded with its button. */ }
    }
  };
}
