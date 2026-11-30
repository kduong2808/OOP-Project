// Python and its libraries stay in an isolated worker.
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
let runtime;
let sparseReady;
const ready = (async () => {
  postMessage({
    type: 'status',
    text: 'Đang tải bộ tính toán Python…'
  });
  const {
    loadPyodide
  } = await import(`${PYODIDE}pyodide.mjs`);
  runtime = await loadPyodide({
    indexURL: PYODIDE
  });
  postMessage({
    type: 'status',
    text: 'Đang chuẩn bị NumPy…'
  });
  await runtime.loadPackage('numpy');
  runtime.FS.mkdirTree('/matrixlab');
  const modules = ['matrix_files.py', 'algorithms.py', 'jacobi.py', 'computations.py', 'project_store.py', 'bridge.py', 'sparse_engine.py', 'sparse_algorithms.py', 'row_reduction.py', 'extra_tools.py'];
  await Promise.all(modules.map(async file => {
    const url = new URL(`python/${file}`, self.location);
    url.search = self.location.search;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Không tải được ${file}`);
    runtime.FS.writeFile(`/matrixlab/${file}`, await response.text());
  }));
  runtime.runPython(
    "import sys; sys.path.insert(0, '/matrixlab'); from bridge import dispatch");
  postMessage({
    type: 'ready',
    version: runtime.runPython("__import__('numpy').__version__")
  });
})();
ready.catch(error => postMessage({
  type: 'init-error',
  error: String(error.message || error)
}));
self.onmessage = async ({
  data: {
    id,
    action,
    payload
  }
}) => {
  try {
    await ready;
    if (action === 'calculate' && (payload.a.sparse || payload.b?.sparse)) {
      if (!sparseReady) {
        postMessage({type: 'sparse-loading', id});
        sparseReady = runtime.loadPackage('scipy').catch(error => {
          sparseReady = undefined;
          throw new Error('Không tải được SciPy. Kiểm tra kết nối mạng rồi thử lại.', {cause: error});
        });
      }
      await sparseReady;
      postMessage({type: 'sparse-started', id});
    }
    runtime.globals.set('request_json', JSON.stringify({
      action,
      payload
    }));
    const result = runtime.runPython('dispatch(request_json)');
    postMessage({
      type: 'result',
      id,
      result: JSON.parse(result)
    });
  } catch (error) {
    const message = String(error.message || error).split('\n').filter(Boolean).at(-1).replace(
      /^(ValueError|TypeError|OSError):\s*/, '');
    postMessage({
      type: 'error',
      id,
      error: message
    });
  } finally {
    runtime?.globals.delete('request_json');
  }
};
