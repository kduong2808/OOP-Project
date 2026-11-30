"""Deterministic numerical, persistence and desktop regression checks.

Run: python -m unittest -v test_review
SciPy is an optional independent oracle used by one test, not a runtime dependency.
"""
import copy
import json
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np

from app import App, OPERATIONS
from computations import calculate, lu, stable_norm, validate_inputs
from matrix_files import Matrix, read_matrix_file, write_matrix_file
from project_store import validate_project
from theme import COLORS


def matrix(values, name="A"):
    return Matrix.from_array(name, values)


class NumericalTests(unittest.TestCase):
    def test_lu_pivots_rectangular_complex_and_rank_deficient(self):
        rng = np.random.default_rng(20261119)
        cases = [np.array([[0, 1], [0, 0], [0, 2]]), np.zeros((4, 3)),
                 np.array([[0, 2], [3, 4]]), np.array([[1, 1], [2, 2]])]
        for m, n in ((1, 1), (2, 5), (5, 2), (8, 8)):
            for _ in range(25):
                cases.extend([rng.normal(size=(m, n)),
                              rng.normal(size=(m, n)) + 1j*rng.normal(size=(m, n))])
        for a in cases:
            with self.subTest(shape=a.shape):
                p, l, u, _ = lu(a)
                np.testing.assert_allclose(a[p], l@u, atol=1e-12, rtol=1e-12)
                np.testing.assert_allclose(l, np.tril(l), atol=1e-12)
                np.testing.assert_allclose(u, np.triu(u), atol=1e-12)
                self.assertEqual(len(set(p)), a.shape[0])

    def test_qr_and_svd_complex_rectangular(self):
        rng = np.random.default_rng(21)
        for shape in ((2, 5), (5, 2), (4, 4)):
            a = rng.normal(size=shape)+1j*rng.normal(size=shape)
            for operation in ("QR", "SVD"):
                _, metrics, _, _ = calculate(operation, matrix(a))
                self.assertLess(max(metrics.values()), 1e-12)

    def test_truncated_svd_has_nonzero_approximation_error(self):
        parts, metrics, _, _ = calculate("SVD", matrix(np.diag([5., 3., 1.])), k=1)
        np.testing.assert_allclose(parts["Giá trị kỳ dị"], [5])
        self.assertAlmostEqual(metrics["Sai số xấp xỉ"], np.sqrt(10/35))
        self.assertLess(metrics["Phần dư bộ ba"], 1e-12)

    def test_complex_eigenpairs(self):
        for a in (np.array([[0., -1], [1, 0]]), np.array([[2, 1j], [-1j, 3]]), np.zeros((3, 3))):
            parts, metrics, _, _ = calculate("Trị riêng", matrix(a))
            np.testing.assert_allclose(a@parts["Vector riêng"], parts["Vector riêng"]*parts["Trị riêng"], atol=1e-12)
            self.assertLess(max(metrics.values()), 1e-12)

    def test_multiple_rhs_and_least_squares(self):
        a = np.array([[3., 1], [1, 2]])
        b = np.array([[2., 4], [1, 3]])
        x = calculate("Giải AX = B", matrix(a), matrix(b, "B"))[0]["Nghiệm X"]
        np.testing.assert_allclose(a@x, b)
        a = np.array([[1., 1], [2, 2], [3, 3]])
        b = np.array([[1.], [0], [2]])
        _, metrics, _, _ = calculate("Bình phương tối thiểu", matrix(a), matrix(b, "B"))
        self.assertLess(metrics["Điều kiện tối ưu"], 1e-12)

    def test_pseudoinverse_penrose_conditions(self):
        _, metrics, _, _ = calculate("Giả nghịch đảo", matrix([[1., 2, 3], [2, 4, 6]]))
        self.assertLess(max(metrics.values()), 1e-12)

    def test_cholesky_rejects_invalid_inputs(self):
        for a in ([[1., 2], [0, 1]], [[1., 0], [0, -1]], [[1., 2, 3]]):
            with self.assertRaises(ValueError):
                calculate("Cholesky", matrix(a))

    def test_dimension_validation_and_k(self):
        a = matrix(np.ones((2, 3)))
        for op, b, k in (("LU_UNKNOWN", None, 0), ("SVD", None, -1), ("SVD", None, 3),
                         ("Trị riêng", None, 0), ("A + B", matrix([[1.]]), 0),
                         ("A × B", matrix([[1.]]), 0), ("Giải AX = B", None, 0),
                         ("Bình phương tối thiểu", matrix([[1.]]), 0)):
            with self.subTest(op=op), self.assertRaises(ValueError):
                validate_inputs(op, a, b, k)

    def test_scaled_norm_avoids_overflow_and_underflow(self):
        for value in (1e200, 1e-200):
            self.assertAlmostEqual(stable_norm([value, value])/value, np.sqrt(2))
            for op in ("LU", "QR", "SVD", "Trị riêng"):
                _, metrics, _, _ = calculate(op, matrix(np.eye(2)*value))
                self.assertTrue(all(np.isfinite(x) for x in metrics.values()))
                self.assertLess(max(metrics.values()), 1e-12)

    def test_overflow_is_not_success(self):
        with self.assertRaises(ValueError):
            calculate("A × B", matrix([[1e200]]), matrix([[1e200]], "B"))

    def test_large_sparse_is_rejected_before_dense_allocation(self):
        a = Matrix.parse("S", "100000 100000\n1 1 2", True)
        with self.assertRaisesRegex(ValueError, "400.000"):
            calculate("LU", a)
        self.assertEqual(a.nnz, 1)

    def test_independent_scipy_oracle(self):
        try:
            from scipy import linalg
        except ImportError:
            self.skipTest("SciPy optional oracle is not installed")
        rng = np.random.default_rng(72)
        a = rng.normal(size=(8, 5)) + 1j*rng.normal(size=(8, 5))
        s = calculate("SVD", matrix(a))[0]["Giá trị kỳ dị"]
        np.testing.assert_allclose(s, linalg.svdvals(a), rtol=1e-12, atol=1e-12)
        b = rng.normal(size=(8, 2))
        x = calculate("Bình phương tối thiểu", matrix(a), matrix(b, "B"))[0]["Nghiệm X"]
        np.testing.assert_allclose(x, linalg.lstsq(a, b)[0], rtol=1e-12, atol=1e-12)


class FileTests(unittest.TestCase):
    def test_roundtrip_sparse_complex_and_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            for source in ("3 4\n1 2 1+2j\n1 2 -1-2j\n3 4 9", "3 4"):
                a = Matrix.parse("S", source, True)
                for extension in ("csv", "npz", "mtx"):
                    path = Path(directory)/f"S.{extension}"
                    write_matrix_file(a, path)
                    b = read_matrix_file(path)
                    self.assertEqual((a.shape, a.values), (b.shape, b.values))

    def test_mtx_rejects_malformed_and_restores_symmetry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"A.mtx"
            for content in ("%%MatrixMarket matrix coordinate real general\n2 2 2\n1 1 3\n",
                            "%%MatrixMarket matrix coordinate real general\n2 2 1\n3 1 3\n",
                            "%%MatrixMarket matrix coordinate complex hermitian\n2 2 1\n1 1 1 1\n"):
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_matrix_file(path)
            path.write_text("%%MatrixMarket matrix coordinate real skew-symmetric\n2 2 1\n2 1 3\n", encoding="utf-8")
            np.testing.assert_array_equal(read_matrix_file(path).dense(), [[0, -3], [3, 0]])

    def test_nonfinite_and_empty_cells_rejected(self):
        for source in ("nan", "inf", "1,,2", "1 2\n3", "1+infj"):
            with self.assertRaises(ValueError):
                Matrix.parse("A", source, False)


class ProjectTests(unittest.TestCase):
    def setUp(self):
        a = matrix([[1.]]).record()
        self.payload = dict(schema_version=1, matrices=[a], runs=[dict(
            id="run1", op="LU", a=a, b=None, k=0, backend="NumPy", result="result", verify="ok",
            details="", ms=1.0, status="Hoàn tất", components={"L": a})])

    def test_legacy_preview_only_accepted(self):
        del self.payload["runs"][0]["components"]
        self.assertEqual(len(validate_project(self.payload, OPERATIONS)[1]), 1)

    def test_invalid_run_fields_rejected(self):
        for field, value in (("result", {}), ("verify", None), ("backend", []), ("ms", float("nan")),
                             ("ms", -1), ("ms", True), ("b", {"bad": 1}), ("k", "2"),
                             ("digits", "bad"), ("status", "unknown"), ("op", "unknown")):
            payload = copy.deepcopy(self.payload)
            payload["runs"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_project(payload, OPERATIONS)

    def test_duplicate_names_and_ids_rejected(self):
        self.payload["matrices"].append(matrix([[2.]], "a").record())
        with self.assertRaises(ValueError):
            validate_project(self.payload, OPERATIONS)
        self.payload["matrices"].pop()
        self.payload["runs"].append(copy.deepcopy(self.payload["runs"][0]))
        with self.assertRaises(ValueError):
            validate_project(self.payload, OPERATIONS)


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.ui = App(self.root)
        self.root.update()

    def tearDown(self):
        if self.ui.worker is not None:
            self.ui.stop_worker()
        self.root.destroy()

    def test_controls_and_inline_validation(self):
        self.ui.op.set("QR")
        self.root.update()
        self.assertFalse(self.ui.k_group.winfo_ismapped())
        self.ui.op.set("SVD")
        self.root.update()
        self.assertTrue(self.ui.k_group.winfo_ismapped())
        self.ui.k.set("-1")
        self.assertFalse(self.ui.validate_k())
        self.assertTrue(self.ui.input_error.get())
        entry = self.ui.cells[0][0]
        entry.delete(0, "end"); entry.insert(0, "nan")
        self.assertFalse(self.ui.validate_cell(0, 0))
        self.assertEqual(entry.cget("style"), "Invalid.Cell.TEntry")

    def test_rejected_project_is_transactional(self):
        before = self.ui.editor_state()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"bad.matrixlab"
            payload = ProjectTests(); payload.setUp()
            payload.payload["runs"][0]["result"] = {}
            path.write_text(json.dumps(payload.payload), encoding="utf-8")
            with patch("app.filedialog.askopenfilename", return_value=str(path)), patch("app.messagebox.showerror") as error:
                self.ui.open()
            self.assertTrue(error.called)
            self.assertEqual(self.ui.editor_state(), before)
            self.assertEqual(self.ui.runs, [])

    def test_editor_replacement_can_be_cancelled(self):
        entry = self.ui.cells[0][0]
        entry.delete(0, "end"); entry.insert(0, "99")
        before = self.ui.editor_state()
        with patch("app.messagebox.askyesno", return_value=False):
            self.ui.create_matrix()
        self.assertEqual(self.ui.editor_state(), before)

    def test_invalid_dimensions_never_spawn_worker(self):
        self.ui.op.set("A × B")
        self.ui.b.set("S")
        with patch("app.messagebox.showerror"):
            self.ui.run()
        self.assertIsNone(self.ui.worker)
        self.assertIn("Số cột", self.ui.input_error.get())

    def test_component_selection_and_running_state(self):
        self.ui.op.set("QR")
        self.ui.run()
        self.assertTrue(self.ui.run_btn.instate(["disabled"]))
        deadline = time.monotonic()+15
        while self.ui.worker is not None and time.monotonic()<deadline:
            self.root.update(); time.sleep(.01)
        self.assertIsNone(self.ui.worker)
        self.assertEqual(self.ui.runs[-1]["status"], "Hoàn tất")
        self.ui.component.set("R")
        self.ui.show_component(object())
        self.assertIn("R · 3 × 3", self.ui.views["Thành phần"].get("1.0", "end"))
        self.assertTrue(self.ui.run_btn.instate(["!disabled"]))

    def test_layout_toolbar_fits_supported_sizes(self):
        for geometry in ("1000x680", "1280x820", "1440x900"):
            self.root.geometry(geometry); self.root.update()
            for button in self.ui.toolbar.values():
                self.assertLessEqual(button.winfo_rootx()+button.winfo_width(), self.root.winfo_rootx()+self.root.winfo_width())
            self.assertGreater(self.ui.run_btn.winfo_height(), 25)


if __name__ == "__main__":
    unittest.main(verbosity=2)
