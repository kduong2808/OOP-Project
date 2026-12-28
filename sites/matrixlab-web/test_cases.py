"""Numbered cases of the report: K01-K08 have known answers, L01-L07 must be refused.

Every K case is solved by both implementations (web core and desktop) against the exact answer.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'dist'/'python'))
sys.path.insert(0, str(HERE.parents[1]))
from algorithms import lu, solve_lu
from bridge import respond
from matrix_files import Matrix
from matrixlab.core import DenseMatrix, MatrixError, OPERATIONS
from matrixlab.storage import MatrixFileService

EPS = 1e-12


def web(op, a, b=None, k=0):
    """Run one web operation; return {component: array} or the error record."""
    payload = dict(op=op, a=Matrix.from_array("A", a).record(), k=k)
    if b is not None:
        payload["b"] = Matrix.from_array("B", b).record()
    reply = json.loads(respond(json.dumps(dict(action="calculate", payload=payload))))
    if not reply["ok"]:
        return reply["error"]
    return {name: Matrix.parse(name, part["source"], part["sparse"]).dense()
            for name, part in reply["result"]["components"].items()}


def desktop(op, a, b=None):
    return OPERATIONS[op].execute(DenseMatrix(a), None if b is None else DenseMatrix(b)).arrays


def column(*values):
    return np.array(values, dtype=float)[:, None]


class KnownAnswerCases(unittest.TestCase):
    def assert_solution(self, a, b, expected, web_op="Giải AX = B", desktop_op="Giải hệ AX = B"):
        for actual in (web(web_op, a, b)["Nghiệm X"], desktop(desktop_op, a, b)["X"]):
            np.testing.assert_allclose(actual, expected, atol=EPS, rtol=0)

    def test_k01_identity(self):
        self.assert_solution(np.eye(3), column(1, 2, 3), column(1, 2, 3))

    def test_k02_symmetric_positive_definite(self):
        self.assert_solution([[4, 1], [1, 3]], column(6, 7), column(1, 2))

    def test_k03_zero_pivot_forces_row_swap(self):
        a = np.array([[0., 2], [3, 4]])
        permutation = lu(a)[0]
        self.assertFalse(np.array_equal(np.asarray(permutation).ravel(), np.arange(len(np.ravel(permutation)))))
        self.assert_solution(a, column(4, 11), column(1, 2))

    def test_k04_least_squares(self):
        self.assert_solution([[1, 0], [1, 1], [1, 2]], column(1, 2, 2), column(7/6, 1/2),
                             "Bình phương tối thiểu", "Bình phương tối thiểu")

    def test_k05_rank_deficient_minimum_norm(self):
        self.assert_solution(np.ones((2, 2)), column(2, 2), column(1, 1),
                             "Bình phương tối thiểu", "Bình phương tối thiểu")

    def test_k06_tridiagonal(self):
        a = 4*np.eye(3) - np.eye(3, k=1) - np.eye(3, k=-1)
        self.assert_solution(a, column(2, 4, 10), column(1, 2, 3))

    def test_k07_singular_values(self):
        a = [[3, 0], [0, 2], [0, 0]]
        np.testing.assert_allclose(web("SVD", a)["Giá trị kỳ dị"].ravel(), [3, 2], atol=EPS)
        np.testing.assert_allclose(np.diag(desktop("SVD", a)["Sigma"]), [3, 2], atol=EPS)

    def test_k08_complex_eigenvalues(self):
        a = [[0, -1], [1, 0]]
        for values in (web("Trị riêng", a)["Trị riêng"], desktop("Trị riêng", a)["Lambda"]):
            np.testing.assert_allclose(np.sort_complex(np.ravel(values)), [-1j, 1j], atol=EPS)


class RefusedCases(unittest.TestCase):
    def assert_refused(self, record, code, text):
        self.assertEqual(record["code"], code)
        self.assertIn(text, record["message"])

    def test_l01_singular_system(self):
        self.assert_refused(web("Giải AX = B", [[1, 2], [2, 4]], column(1, 2)),
                            "SINGULAR_SYSTEM", "Hệ suy biến hoặc gần suy biến.")
        # Boundary: the smallest useful pivot is accepted, a relative pivot of eps is not.
        solve_lu(np.diag([1.0, 1e-12]), np.ones((2, 1)))
        with self.assertRaises(ValueError):
            solve_lu(np.diag([1.0, 1e-16]), np.ones((2, 1)))

    def test_l02_indefinite_cholesky(self):
        self.assert_refused(web("Cholesky", [[1, 2], [2, 1]]),
                            "NOT_POSITIVE_DEFINITE", "Cholesky yêu cầu ma trận xác định dương.")

    def test_l03_rectangular_solve(self):
        self.assert_refused(web("Giải AX = B", np.ones((3, 2)), column(1, 2, 3)),
                            "INVALID_INPUT", "yêu cầu ma trận A vuông")

    def test_l04_wrong_rows_in_b(self):
        self.assert_refused(web("Giải AX = B", np.eye(3), column(1, 2)),
                            "INVALID_INPUT", "Số hàng của B phải bằng số hàng của A.")

    def test_l05_overflow(self):
        huge = np.full((2, 2), 1e200)
        self.assert_refused(web("A × B", huge, huge), "OUT_OF_RANGE", "Phép tính vượt miền số")

    def test_l06_sparse_lu_budget(self):
        line = sparse.diags([-np.ones(31), 2*np.ones(32), -np.ones(31)], [-1, 0, 1])
        a = (sparse.kron(sparse.eye(32), line) + sparse.kron(line, sparse.eye(32))).tocoo()
        source = "\n".join([f"{a.shape[0]} {a.shape[1]}"] + [
            f"{i+1} {j+1} {v}" for i, j, v in zip(a.row, a.col, a.data)])
        payload = dict(op="LU", a=dict(name="A", source=source, sparse=True))
        reply = json.loads(respond(json.dumps(dict(action="calculate", payload=payload))))
        self.assertFalse(reply["ok"])
        self.assert_refused(reply["error"], "BUDGET_EXCEEDED", "quá nhiều bước khử")

    def test_l07_session_version(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"phien.matrixlab"
            path.write_text(json.dumps(dict(version=2, operation="SVD", matrices={})), encoding="utf-8")
            with self.assertRaisesRegex(MatrixError, "Phiên bản tệp phiên chưa được hỗ trợ.") as caught:
                MatrixFileService.load_session(path)
        self.assertEqual(caught.exception.code, "INVALID_FILE")


if __name__ == "__main__":
    unittest.main()
