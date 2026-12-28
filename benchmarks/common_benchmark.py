"""python benchmarks/common_benchmark.py

LU, QR (calculator) and CG, SD (lab) on the same systems, in the same process, behind the
same LinearSolver contract. Each system is a session written by the lab code (seed 42).
"""
import csv
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT/"sites"/"matrixlab-web"/"dist"
sys.path.insert(0, str(WEB/"python"))
from direct_solvers import LUSolver, QRSolver
from iterative_solvers import ConjugateGradientSolver, SteepestDescentSolver
from solver_contract import LinearProblem

SIZES, TOLERANCE, LIMIT, SEED = (16, 32, 64, 128), 1e-9, 100_000, 42
SCRIPT = """const {TridiagonalSystem}=require(process.argv[1]);
const s=new TridiagonalSystem({diagonal:2,off:-1,solution:'random'},+process.argv[3],+process.argv[2]);
process.stdout.write(JSON.stringify({session:s.desktopSession(),exact:[...s.exact]}))"""


def system(n):
    data = json.loads(subprocess.run(["node", "-e", SCRIPT, str(WEB/"lab"/"solver.js"), str(n), str(SEED)],
                                     capture_output=True, text=True, check=True).stdout)
    record = data["session"]["matrices"]
    a = np.zeros((n, n))
    a[record["A"]["row"], record["A"]["col"]] = record["A"]["real"]
    return LinearProblem(a, np.array(record["B"]["real"])), np.array(data["exact"])[:, None]


def main():
    solvers = [("Bàn tính", LUSolver()), ("Bàn tính", QRSolver()),
               ("Phòng thí nghiệm", ConjugateGradientSolver(TOLERANCE, LIMIT)),
               ("Phòng thí nghiệm", SteepestDescentSolver(TOLERANCE, LIMIT))]
    rows = []
    for n in SIZES:
        problem, exact = system(n)
        for part, solver in solvers:
            report = solver.solve(problem)  # warm-up; also gives the values below
            times = []
            while len(times) < 5 or (sum(times) < 0.5 and len(times) < 201):
                start = time.perf_counter()
                solver.solve(problem)
                times.append(time.perf_counter() - start)
            rows.append(dict(n=n, method=solver.name, subsystem=part, repeats=len(times),
                             median_ms=statistics.median(times)*1000, min_ms=min(times)*1000,
                             steps="" if report.steps is None else report.steps, converged=report.converged,
                             relative_residual=problem.relative_residual(report.solution),
                             solution_error=float(np.linalg.norm(report.solution - exact)/np.linalg.norm(exact))))
            print(rows[-1], flush=True)
    with open(ROOT/"benchmarks"/"results"/"common_benchmark.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
