"""python benchmarks/direct_times.py

Time of the direct methods for six sizes (same matrices as the accuracy table), and the six
lab presets solved by the web sparse LU, the desktop SuperLU and the lab CG. Times are medians
and include the verification that each operation always performs.
"""
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT/"sites"/"matrixlab-web"/"dist"
sys.path[:0] = [str(WEB/"python"), str(ROOT)]
import scipy.sparse.linalg  # noqa: F401  (loaded before timing)
from bridge import dispatch
from computations import calculate
from matrix_files import Matrix
from matrixlab.core import DenseMatrix, OPERATIONS
from matrixlab.storage import MatrixFileService
from sparse_engine import calculate_sparse

SIZES = (4, 8, 16, 32, 64, 128)
SCRIPT = """const lab=process.argv[1]; Object.assign(globalThis,require(lab+'/solver.js'));
const c=JSON.parse(require('fs').readFileSync(lab+'/config.json'));
process.stdout.write(JSON.stringify(c.presets.map(p=>{const s=new TridiagonalSystem(p,c.seed),r=new Iteration(s,new ConjugateGradient(),c);
while(!r.done)r.step(); return {name:p.name,n:p.size,session:s.desktopSession(),x:[...r.x],steps:r.history.length-1};})))"""


def median_ms(action):
    action()
    times = []
    while len(times) < 5 or (sum(times) < 0.4 and len(times) < 101):
        start = time.perf_counter()
        action()
        times.append(time.perf_counter() - start)
    return statistics.median(times)*1000


def write(name, rows):
    with open(ROOT/"benchmarks"/"results"/name, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row, flush=True)


def sizes():
    generator = np.random.default_rng(52)
    rows = []
    for n in SIZES:
        a = generator.normal(size=(n, n))
        b = a @ np.ones((n, 1))
        spd = a @ a.T + n*np.eye(n)
        web = {name: Matrix.from_array("A", value) for name, value in (("a", a), ("b", b), ("spd", spd))}
        desktop_a, desktop_b = DenseMatrix(a), DenseMatrix(b)
        rows.append(dict(
            n=n, condition=float(np.linalg.cond(a)),
            lu=median_ms(lambda: calculate("LU", web["a"])), qr=median_ms(lambda: calculate("QR", web["a"])),
            cholesky=median_ms(lambda: calculate("Cholesky", web["spd"])),
            svd=median_ms(lambda: calculate("SVD", web["a"])),
            solve_web=median_ms(lambda: calculate("Giải AX = B", web["a"], web["b"])),
            solve_desktop=median_ms(lambda: OPERATIONS["Giải hệ AX = B"].execute(desktop_a, desktop_b))))
    return rows


def presets():
    output = subprocess.run(["node", "-e", SCRIPT, str(WEB/"lab")], capture_output=True, text=True,
                            encoding="utf-8", check=True).stdout
    rows = []
    for item in json.loads(output):
        opened = json.loads(dispatch(json.dumps(dict(action="project", payload=item["session"]))))["matrices"]
        a, b = (Matrix.parse(part["name"], part["source"], part["sparse"]) for part in opened)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"he.matrixlab"
            path.write_text(json.dumps(item["session"]), encoding="utf-8")
            matrices, _ = MatrixFileService.load_session(path)
        solve = OPERATIONS["Giải hệ AX = B"]
        dense_a, dense_b = a.dense(), b.dense()
        payload = json.dumps(dict(action="calculate", payload=dict(op="Giải AX = B", a=a.record(), b=b.record())))
        part = json.loads(dispatch(payload))["components"]["Nghiệm X"]
        solutions = dict(web=Matrix.parse("X", part["source"], part["sparse"]).dense(),
                         desktop=solve.execute(matrices["A"], matrices["B"]).arrays["X"],
                         cg=np.array(item["x"])[:, None])
        size = np.linalg.norm(dense_b)

        def residual(x):
            error = np.linalg.norm(dense_a @ x - dense_b)
            return float(error/size) if size else float(error)

        rows.append(dict(
            name=item["name"], n=item["n"],
            lu_difference=float(abs(solutions["web"] - solutions["desktop"]).max()),
            cg_difference=float(abs(solutions["cg"] - solutions["desktop"]).max()), cg_steps=item["steps"],
            residual_web=residual(solutions["web"]), residual_desktop=residual(solutions["desktop"]),
            residual_cg=residual(solutions["cg"]),
            web_ms=median_ms(lambda: calculate_sparse("Giải AX = B", a, b)),
            desktop_ms=median_ms(lambda: solve.execute(matrices["A"], matrices["B"]))))
    return rows


if __name__ == "__main__":
    write("direct_times.csv", sizes())
    write("preset_times.csv", presets())
