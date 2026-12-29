"""Test the exact JSON bridge shipped in dist/python without a browser dependency."""
import base64
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).parent/'dist'/'python'))
from bridge import dispatch, OPERATIONS
from matrix_files import Matrix
from computations import solve_lu


def call(action, payload):
    return json.loads(dispatch(json.dumps(dict(action=action, payload=payload))))


class DenseSolveTests(unittest.TestCase):
    def test_real_a_with_complex_multiple_rhs(self):
        a = np.array([[0., 2.], [3., 4.]])
        expected = np.array([[1j, 2], [3, 4j]])
        np.testing.assert_allclose(solve_lu(a, a @ expected), expected, atol=1e-12)


def coo_record(values, name="A"):
    coordinates = sparse.coo_matrix(values)
    entries = tuple(zip(coordinates.row.tolist(), coordinates.col.tolist(), coordinates.data.tolist()))
    return Matrix(name, coordinates.shape, entries, sparse=True).record()


def component(result, name):
    record = result["components"][name]
    matrix = Matrix.parse(record["name"], record["source"], record["sparse"])
    if not matrix.sparse:
        return np.asarray(matrix.values)
    items = matrix.values
    return sparse.coo_matrix(([v for _, _, v in items], ([i for i, _, _ in items], [j for _, j, _ in items])),
                             shape=matrix.shape).tocsr()


class WebBridgeTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(name='A', source='4 1 2\n1 3 0\n2 0 5', sparse=False)
        self.b = dict(name='B', source='1 0 0\n0 1 0\n0 0 1', sparse=False)

    def test_jacobi_preserves_small_representable_singular_value(self):
        a = dict(name="A", source="1 0\n0 1e-170", sparse=False)
        result = call("calculate", dict(op="SVD", a=a))
        self.assertIn("Jacobi", result["backend"])
        np.testing.assert_allclose(component(result, "Giá trị kỳ dị").ravel(),
                                   [1.0, 1e-170], atol=0, rtol=1e-12)

    def test_desktop_lab_session_can_be_opened_and_solved_on_web(self):
        session = {"version": 1, "operation": "Giải hệ AX = B", "matrices": {
            "A": {"sparse": True, "shape": [2, 2], "row": [0, 1], "col": [0, 1],
                  "real": [2, 3], "imag": [0, 0]},
            "B": {"sparse": False, "real": [[2], [3]], "imag": [[0], [0]]}}}
        project = call("project", session)
        self.assertEqual(project["editor"]["op"], "Giải AX = B")
        self.assertEqual(project["editor"]["bDraft"]["name"], "B")
        a, b = project["matrices"]
        result = call("calculate", dict(op="Giải AX = B", a=a, b=b))
        np.testing.assert_allclose(component(result, "Nghiệm X"), [[1], [1]])
        session["matrices"]["B"]["imag"] = [[0, 0]]
        with self.assertRaises(ValueError):
            call("project", session)

    def test_all_operations_return_exportable_finite_components(self):
        for op in OPERATIONS:
            with self.subTest(op=op):
                a, b = self.a, self.b
                if op == "Biến đổi 2D":
                    a = dict(name="A", source="0 -1\n1 0", sparse=False)
                    b = dict(name="B", source="2\n1", sparse=False)
                options = dict(rowAction="swap", targetRow=1, sourceRow=2,
                               source=(Path(__file__).parent / 'dist/python/samples/khung.py').read_text(encoding='utf-8'))
                result = call('calculate', dict(op=op, a=a, b=b, k=0, digits=7, options=options))
                self.assertTrue(result['components'])
                self.assertGreaterEqual(result['ms'], 0)
                for name, part in result['components'].items():
                    matrix = Matrix.parse(part['name'], part['source'], part['sparse'])
                    self.assertTrue(matrix.shape)
                    exported = call('export', dict(matrix=part, extension='npz'))
                    loaded = call('import', dict(filename='result.npz', data=exported['data']))
                    self.assertEqual(matrix.values, Matrix.parse('result', loaded['source'], loaded['sparse']).values)

    def test_study_tools_check_row_edits_properties_spaces_and_rotation(self):
        a = dict(name="A", source="1 2 3\n2 4 6", sparse=False)
        add = dict(rowAction="add", sourceRow=1, targetRow=2, factor="-2")
        result = call("calculate", dict(op="Biến đổi sơ cấp", a=a, options=add))
        np.testing.assert_allclose(component(result, "A sau biến đổi"), [[1, 2, 3], [0, 0, 0]])
        scale = dict(rowAction="scale", targetRow=1, factor="1j")
        result = call("calculate", dict(op="Biến đổi sơ cấp", a=a, options=scale))
        np.testing.assert_allclose(component(result, "A sau biến đổi")[0], [1j, 2j, 3j])
        scale["factor"] = "0"
        with self.assertRaises(ValueError):
            call("calculate", dict(op="Biến đổi sơ cấp", a=a, options=scale))

        result = call("calculate", dict(op="Không gian vector", a=a))
        np.testing.assert_allclose(component(result, "Cơ sở không gian cột"), [[1], [2]])
        np.testing.assert_allclose(component(result, "Cơ sở không gian hàng"), [[1, 2, 3]])
        np.testing.assert_allclose(np.array([[1, 2, 3], [2, 4, 6]]) @
                                   component(result, "Cơ sở không gian nghiệm"), 0)
        a = dict(name="A", source="4 0\n0 2", sparse=False)
        result = call("calculate", dict(op="Tính chất ma trận", a=a))
        self.assertIn("Số điều kiện κ₂: 2", result["details"])
        self.assertIn("Xác định dương Hermitian: Có", result["details"])
        a["source"] = "0 -1\n1 0"
        b = dict(name="B", source="2\n1", sparse=False)
        result = call("calculate", dict(op="Biến đổi 2D", a=a, b=b))
        np.testing.assert_allclose(component(result, "Vector sau biến đổi"), [[-1], [2]])

    def test_compare_methods_on_same_complex_hermitian_system(self):
        a = dict(name="A", source="4 1j\n-1j 3", sparse=False)
        b = dict(name="B", source="1 0\n2 0", sparse=False)
        op = "So sánh LU / QR / CG / SD"
        result = call("calculate", dict(op=op, a=a, b=b))
        coefficients = np.array([[4, 1j], [-1j, 3]])
        for name in ["LU", "QR", "CG", "SD"]:
            x = component(result, f"Nghiệm X · {name}")
            np.testing.assert_allclose(coefficients @ x, [[1, 0], [2, 0]], atol=1e-9)
        a["source"] = "0 1\n1 0"
        result = call("calculate", dict(op=op, a=a, b=b))
        self.assertEqual(set(result["components"]), {"Nghiệm X · LU", "Nghiệm X · QR"})

    def test_rref_skips_empty_columns_and_pivots_rows(self):
        a = dict(name="A", source="0 0 2\n0 1 3", sparse=False)
        result = call("calculate", dict(op="RREF", a=a))
        np.testing.assert_allclose(component(result, "RREF của A"), [[0, 1, 0], [0, 0, 1]])
        self.assertTrue(any("Đổi hàng" in step["label"] for step in result["steps"]))

    def test_rref_classifies_multiple_rhs_and_returns_nullspace_basis(self):
        a = dict(name="A", source="1 2 3\n2 4 6", sparse=False)
        b = dict(name="B", source="1j 0\n2j 1", sparse=False)
        result = call("calculate", dict(op="Giải hệ bằng RREF", a=a, b=b))
        self.assertIn("Cột 1 của B: vô số nghiệm", result["details"])
        self.assertIn("Cột 2 của B: vô nghiệm", result["details"])
        coefficients = np.array([[1, 2, 3], [2, 4, 6]])
        np.testing.assert_allclose(coefficients @ component(result, "Nghiệm riêng cột 1"), [[1j], [2j]])
        np.testing.assert_allclose(coefficients @ component(result, "Cơ sở không gian nghiệm thuần nhất"), 0)

    def test_lu_trace_uses_the_actual_factorization(self):
        a = dict(name="A", source="0 2\n3 4", sparse=False)
        result = call("calculate", dict(op="LU", a=a))
        self.assertIn("Đổi hàng", result["steps"][1]["label"])
        self.assertEqual(result["steps"][-1]["matrix"]["source"], result["components"]["L"]["source"])

    def test_dense_solver_steps_match_final_components(self):
        for op, name in (("QR", "Q"), ("Cholesky", "L"), ("Giải AX = B", "Nghiệm X")):
            with self.subTest(op=op):
                payload = dict(op=op, a=self.a, b=self.b if op == "Giải AX = B" else None)
                result = call("calculate", payload)
                self.assertGreater(len(result["steps"]), 2)
                self.assertEqual(result["steps"][-1]["matrix"]["source"], result["components"][name]["source"])
        a = dict(name="A", source="\n".join(["1"] * 13), sparse=False)
        result = call("calculate", dict(op="QR", a=a))
        self.assertFalse(result["steps"])
        self.assertIn("12 hàng", result["details"])

    def test_all_three_file_formats_preserve_complex_sparse_and_empty(self):
        for sparse, source in ((False, '1 1+2j\n0 -3'), (True, '1000 2000\n1 2 1+2j'), (True, '5 6')):
            for extension in ('csv', 'mtx', 'npz'):
                with self.subTest(sparse=sparse, extension=extension):
                    matrix = dict(name='S', source=source, sparse=sparse)
                    result = call('export', dict(matrix=matrix, extension=extension))
                    loaded = call('import', dict(filename=f'S.{extension}', data=result['data']))
                    a, b = Matrix.parse('S', source, sparse), Matrix.parse('S', loaded['source'], loaded['sparse'])
                    self.assertEqual(a.shape, b.shape)
                    self.assertEqual(tuple(a.nonzeros()), tuple(b.nonzeros()))

    def test_invalid_input_is_rejected_without_a_result(self):
        for a in (dict(self.a, source='nan'), dict(self.a, source='1,,2'), dict(self.a, source='1 2\n3')):
            with self.assertRaises(ValueError):
                call('calculate', dict(op='LU', a=a, k=0, digits=7))

    def test_invalid_dimensions_k_and_limits(self):
        for payload in (dict(op='SVD', a=self.a, k=-1), dict(op='SVD', a=self.a, k=4),
                        dict(op='A × B', a=self.a, b=dict(self.b, source='1')),
                        dict(op='LU', a=dict(name='S',source='100000 100000\n1 1 2',sparse=True))):
            with self.assertRaises(ValueError):
                call('calculate', payload)

    def test_persisted_snapshots_are_independent(self):
        result = call('calculate', dict(op='LU', a=self.a, k=0, digits=7))
        run = dict(id='one', op='LU', a=copy.deepcopy(self.a), b=None, k=0, digits=7,
                   result='preview', verify='verify', status='Hoàn tất', **result)
        project = dict(schema_version=1, matrices=[self.a], runs=[run])
        self.assertEqual(call('project', project), project)
        self.a['source'] = '999'
        self.assertNotEqual(project['runs'][0]['a']['source'], self.a['source'])

    def test_reject_bad_web_metrics_previews_and_plot(self):
        result = call('calculate', dict(op='LU', a=self.a, k=0, digits=7))
        run = dict(id='one', op='LU', a=self.a, b=None, k=0, digits=7,
                   result='preview', verify='verify', status='Hoàn tất', **result)
        for key, value in (('metrics', {'x': 'bad'}), ('previews', {'L': {}}),
                           ('matrix', dict(name='A',shape=[3,3],nnz=1,positions=[[9,9]]))):
            damaged = copy.deepcopy(run); damaged[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                call('project', dict(schema_version=1, matrices=[self.a], runs=[damaged]))

    def test_sparse_large_system_and_factors_never_use_dense_matrix(self):
        n = 1_200
        a = sparse.diags([-np.ones(n-1), 4*np.ones(n), -np.ones(n-1)], [-1, 0, 1], format="csr")
        b = np.column_stack((a @ np.ones(n), a @ np.arange(n)))
        records = dict(a=coo_record(a), b=Matrix.from_array("B", b).record())
        with patch.object(Matrix, "dense", side_effect=AssertionError("unexpected dense conversion")):
            lu = call("calculate", dict(op="LU", a=records["a"]))
            result = call("calculate", dict(op="Giải AX = B", **records))
            cholesky = call("calculate", dict(op="Cholesky", a=records["a"]))
        p = component(lu, "p (hàng, từ 1)").ravel() - 1
        q = component(lu, "q (cột, từ 1)").ravel() - 1
        delta = a[p.astype(int), :][:, q.astype(int)] - component(lu, "L") @ component(lu, "U")
        self.assertLess(np.linalg.norm(delta.data), 1e-10)
        np.testing.assert_allclose(component(result, "Nghiệm X")[:, 0], 1)
        np.testing.assert_allclose(component(result, "Nghiệm X")[:, 1], np.arange(n), atol=1e-10)
        p = component(cholesky, "p (chỉ số từ 1)").ravel().astype(int) - 1
        delta = a[p, :][:, p] - component(cholesky, "L") @ component(cholesky, "Lᴴ")
        self.assertLess(np.linalg.norm(delta.data), 1e-10)

    def test_rectangular_and_singular_lu_with_alternative_pivots(self):
        for values in ([[0, 1, 2], [2, 1, 0], [4, 2, 0], [2, 5, 1]],
                       [[0, 1, 4, 6], [1j, 2, 0, 3]],
                       [[0, 2, 4], [0, 0, 0], [0, 4, 8]]):
            a = np.asarray(values)
            with patch.object(Matrix, "dense", side_effect=AssertionError):
                lu = call("calculate", dict(op="LU", a=coo_record(a)))
            p = component(lu, "p (chỉ số từ 1)").ravel().astype(int) - 1
            np.testing.assert_allclose((component(lu, "L") @ component(lu, "U")).toarray(),
                                       a[p], atol=1e-12)

    def test_sparse_qr_complex_and_large_banded(self):
        rng = np.random.default_rng(52)
        for shape in ((8, 3), (3, 8), (6, 6)):
            a = rng.normal(size=shape) + 1j * rng.normal(size=shape)
            result = call("calculate", dict(op="QR", a=coo_record(a)))
            q, r = component(result, "Q"), component(result, "R")
            np.testing.assert_allclose((q @ r).toarray(), a, atol=1e-12)
            np.testing.assert_allclose((q.conj().T @ q).toarray(), np.eye(min(shape)), atol=1e-12)
        n = 2_000
        a = sparse.diags([np.ones(n-1), 3*np.ones(n)], [-1, 0])
        result = call("calculate", dict(op="QR", a=coo_record(a)))
        self.assertIn("Xoay Q (i, j, c, s)", result["components"])
        self.assertTrue(result["components"]["R"]["sparse"])
        self.assertLess(max(result["metrics"].values()), 1e-10)

    def test_sparse_partial_svd_and_eigen_on_large_diagonal(self):
        diagonal = np.r_[np.ones(1197), 3.0, 4.0, 7.0]
        record = coo_record(sparse.diags(diagonal))
        with patch.object(Matrix, "dense", side_effect=AssertionError):
            svd = call("calculate", dict(op="SVD", a=record, k=3))
            eig = call("calculate", dict(op="Trị riêng", a=record, k=3))
        np.testing.assert_allclose(component(svd, "Giá trị kỳ dị").ravel(), [7, 4, 3])
        np.testing.assert_allclose(component(eig, "Trị riêng").ravel(), [7, 4, 3])
        self.assertLess(svd["metrics"]["Phần dư bộ ba"], 1e-10)
        self.assertLess(eig["metrics"]["Phần dư lớn nhất"], 1e-10)
        with self.assertRaisesRegex(ValueError, "k = 0"):
            call("calculate", dict(op="SVD", a=record, k=0))
        s = call("calculate", dict(op="SVD", a=coo_record(np.diag([2.0, 3.0])), k=1))
        np.testing.assert_allclose(component(s, "Giá trị kỳ dị").ravel(), [3])

    def test_sparse_arithmetic_stats_and_complex_lsmr(self):
        n = 3_000
        a = sparse.diags(np.full(n, 2.0 + 1j), format="csr")
        b = coo_record(sparse.diags(np.full(n, 4.0), format="csr"), "B")
        record = coo_record(a)
        for op, value in (("A + B", 6 + 1j), ("A − B", -2 + 1j), ("A × B", 8 + 4j)):
            result = call("calculate", dict(op=op, a=record, b=b))
            np.testing.assert_allclose(component(result, "Kết quả").diagonal(), value)
        statistics = call("calculate", dict(op="Thống kê", a=record))
        self.assertEqual(int(component(statistics, "Hạng cấu trúc (cận trên)").item()), n)
        rhs = coo_record(np.full((n, 1), 3.0 + 4j), "B")
        result = call("calculate", dict(op="Bình phương tối thiểu", a=record, b=rhs))
        np.testing.assert_allclose(component(result, "Nghiệm X"), (3 + 4j)/(2 + 1j))
        exported = call("export", dict(matrix=record, extension="npz"))
        self.assertEqual(call("import", dict(filename="A.npz", data=exported["data"]))["nnz"], n)

    def test_project_retains_independent_b_editor_draft_and_old_schema(self):
        editor = dict(name="A", source="1", sparse=False, raw=False, cells=[["1"]],
                      op="Giải AX = B", b="B", k="0")
        payload = dict(schema_version=1, matrices=[self.a, self.b], runs=[], editor=editor)
        self.assertEqual(call("project", payload), payload)
        editor["bDraft"] = dict(name="B", source="3 1\n1 1 2", sparse=True, raw=True)
        self.assertEqual(call("project", payload), payload)
        editor["bDraft"]["raw"] = False
        with self.assertRaises(ValueError):
            call("project", payload)

    def test_svd_image_compression_and_denoising_with_jacobi(self):
        rng = np.random.default_rng(123)
        x = np.linspace(0, 1, 24)
        xx, yy = np.meshgrid(x, x)
        clean = 128.0 + 70.0 * np.outer(np.sin(np.pi * x), np.cos(np.pi * x))
        noisy = np.clip(clean + rng.normal(0.0, 22.0, size=clean.shape), 0.0, 255.0)
        result = call("svd_image", dict(rows=24, cols=24, data=noisy.ravel().tolist()))
        self.assertIn("Jacobi", result["backend"])
        self.assertEqual(result["rows"], 24)
        self.assertEqual(result["cols"], 24)
        self.assertEqual(result["kMax"], 24)
        self.assertGreaterEqual(result["ms"], 0.0)
        u = np.asarray(result["u"])
        s = np.asarray(result["s"])
        vh = np.asarray(result["vh"])
        np.testing.assert_allclose((u * s) @ vh, noisy, atol=1e-10)
        # Truncated reconstruction at low rank k=2 filters noise vs noisy input
        k = 2
        denoised = np.clip((u[:, :k] * s[:k]) @ vh[:k, :], 0.0, 255.0)
        self.assertLess(np.linalg.norm(denoised - clean), np.linalg.norm(noisy - clean))

    def test_svd_image_rectangular_and_validation(self):
        rect = np.arange(12.0).reshape(3, 4)
        result = call("svd_image", dict(rows=3, cols=4, data=rect.ravel().tolist()))
        self.assertEqual(result["kMax"], 3)
        u = np.asarray(result["u"])
        s = np.asarray(result["s"])
        vh = np.asarray(result["vh"])
        np.testing.assert_allclose((u * s) @ vh, rect, atol=1e-11)
        for bad in (
            dict(rows=0, cols=4, data=[]),
            dict(rows=2, cols=2, data=[1.0, 2.0, 3.0]),
            dict(rows=2, cols=2, data=[1.0, 2.0, 3.0, float("nan")]),
        ):
            with self.assertRaises(ValueError):
                dispatch(json.dumps(dict(action="svd_image", payload=bad)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
