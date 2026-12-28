"""Ghi tám ca chuẩn K01-K08 ra tệp phiên và hai ma trận Poisson hai chiều ra Matrix Market.

Chạy từ thư mục gốc của dự án: python data/tao_ca_chuan.py
"""
import csv
from pathlib import Path
import sys

import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from matrixlab.core import DenseMatrix
from matrixlab.storage import MatrixFileService

SOLVE, LEAST_SQUARES = "Giải hệ AX = B", "Bình phương tối thiểu"
# Mã, phép tính, A, B, đáp số tính tay. K07 và K08 không dùng B; tệp phiên luôn cần đủ hai ma trận.
CASES = [
    ("K01", SOLVE, np.eye(3), [1, 2, 3], "x = (1; 2; 3)"),
    ("K02", SOLVE, [[4, 1], [1, 3]], [6, 7], "x = (1; 2)"),
    ("K03", SOLVE, [[0, 2], [3, 4]], [4, 11], "x = (1; 2)"),
    ("K04", LEAST_SQUARES, [[1, 0], [1, 1], [1, 2]], [1, 2, 2], "x = (7/6; 1/2)"),
    ("K05", LEAST_SQUARES, [[1, 1], [1, 1]], [2, 2], "x = (1; 1), nghiệm chuẩn nhỏ nhất"),
    ("K06", SOLVE, [[4, -1, 0], [-1, 4, -1], [0, -1, 4]], [2, 4, 10], "x = (1; 2; 3)"),
    ("K07", "SVD", [[3, 0], [0, 2], [0, 0]], [0, 0, 0], "giá trị kỳ dị 3; 2"),
    ("K08", "Trị riêng", [[0, -1], [1, 0]], [0, 0], "trị riêng i; -i"),
]


def poisson(n):
    line = sparse.diags([-np.ones(n-1), 2*np.ones(n), -np.ones(n-1)], [-1, 0, 1])
    return (sparse.kron(sparse.eye(n), line) + sparse.kron(line, sparse.eye(n))).tocoo()


def main():
    cases, matrices = HERE/"ca_chuan", HERE/"ma_tran"
    cases.mkdir(exist_ok=True)
    matrices.mkdir(exist_ok=True)
    with open(cases/"dap_an.csv", "w", encoding="utf-8-sig", newline="") as stream:
        table = csv.writer(stream)
        table.writerow(["Mã", "Phép tính", "Đáp số"])
        for code, operation, a, b, answer in CASES:
            session = {"A": DenseMatrix(a), "B": DenseMatrix(np.array(b, dtype=float)[:, None])}
            MatrixFileService.save_session(cases/f"{code}.matrixlab", session, operation)
            table.writerow([code, operation, answer])
    for n in (16, 32):
        MatrixFileService.save(str(matrices/f"poisson_{n}x{n}.mtx"), poisson(n))
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Đã ghi {len(CASES)} ca chuẩn và 2 ma trận Poisson.")


if __name__ == "__main__":
    main()
