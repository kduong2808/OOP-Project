"""python benchmarks/probe_detection.py

How often the sparse check notices a damaged LU factor: Poisson 256 x 256, 200 trials per size of damage.
"""
import csv
from pathlib import Path
import sys

import numpy as np
from scipy import sparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"sites"/"matrixlab-web"/"dist"/"python"))
from sparse_algorithms import sparse_lu
from sparse_engine import _factor_probes

THRESHOLD, TRIALS, GRID, SEED = 1e-12, 200, 16, 2026


def main():
    line = sparse.diags([-np.ones(GRID-1), 2*np.ones(GRID), -np.ones(GRID-1)], [-1, 0, 1])
    a = (sparse.kron(sparse.eye(GRID), line) + sparse.kron(line, sparse.eye(GRID))).tocsr()
    n = a.shape[0]
    order, lower, upper = sparse_lu(a)
    pa = a[order]
    rng = np.random.default_rng(SEED)
    rows = []
    for delta in (1e-2, 1e-4, 1e-6, 1e-8, 1e-10):
        found, ratios = np.zeros(3, int), []
        for _ in range(TRIALS):
            l, u = lower.copy(), upper.copy()
            target = l if rng.random() < 0.5 else u
            target.data[rng.integers(target.nnz)] *= 1 + delta
            full = sparse.linalg.norm(pa - l @ u)/sparse.linalg.norm(a)
            probe = _factor_probes(pa, l, u)
            old = probe/np.sqrt(n)  # the formula used before the fix
            found += np.array([full, old, probe]) > THRESHOLD
            if full > 1e-14:
                ratios.append(probe/full)
        rows.append(dict(delta=delta, full=found[0], old_formula=found[1], fixed=found[2],
                         median_ratio=np.median(ratios), min_ratio=min(ratios), max_ratio=max(ratios), used=len(ratios)))
        print(rows[-1])
    print("undamaged:", _factor_probes(pa, lower, upper), sparse.linalg.norm(pa - lower @ upper)/sparse.linalg.norm(a))
    with open(ROOT/"benchmarks"/"results"/"probe_detection.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
