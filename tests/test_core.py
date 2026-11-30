import tempfile
import unittest
from pathlib import Path
import numpy as np
from scipy import sparse
from matrixlab.core import DenseMatrix, SparseMatrix, OPERATIONS, parse_matrix, MatrixError
from matrixlab.storage import MatrixFileService as Files


class NumericalTests(unittest.TestCase):
    def test_decompositions(self):
        rng = np.random.default_rng(7)
        for shape in [(4, 4), (6, 3), (3, 6)]:
            for complex_input in [False, True]:
                a = rng.normal(size=shape)
                if complex_input: a = a + 1j * rng.normal(size=shape)
                for name in ['LU', 'QR', 'SVD']:
                    result = OPERATIONS[name].execute(DenseMatrix(a))
                    self.assertLess(result.metrics['Sai số tái tạo tương đối'], 1e-12)

    def test_zero_and_rank_deficient(self):
        for a in [np.zeros((3, 3)), np.ones((3, 3))]:
            for name in ['LU', 'QR', 'SVD']:
                result = OPERATIONS[name].execute(DenseMatrix(a))
                self.assertLess(result.metrics['Sai số tái tạo tương đối'], 1e-12)

    def test_solve_dense_sparse(self):
        a = np.array([[4., 1], [1, 3]])
        expected = np.array([[1., 2], [2, 3]])
        b = DenseMatrix(a @ expected)
        for cls in [DenseMatrix, SparseMatrix]:
            actual = OPERATIONS['Giải hệ AX = B'].execute(cls(a), b).arrays['X']
            np.testing.assert_allclose(actual, expected)

    def test_least_squares(self):
        a = np.array([[1., 1], [1, 2], [1, 3]])
        b = np.array([[2.], [2], [4]])
        for cls in [DenseMatrix, SparseMatrix]:
            x = OPERATIONS['Bình phương tối thiểu'].execute(cls(a), DenseMatrix(b)).arrays['X']
            np.testing.assert_allclose(a.T @ (a @ x - b), 0, atol=1e-10)

    def test_complex_eigenvalues(self):
        a = DenseMatrix([[0, -1], [1, 0]])
        result = OPERATIONS['Trị riêng'].execute(a)
        np.testing.assert_allclose(np.sort_complex(result.arrays['Lambda'].ravel()), [-1j, 1j], atol=1e-12)
        self.assertLess(result.metrics['Sai số phần dư'], 1e-12)

    def test_sparse_eigenvalues(self):
        a = SparseMatrix(sparse.diags(np.arange(1., 11)))
        result = OPERATIONS['Trị riêng'].execute(a, k=2)
        np.testing.assert_allclose(np.sort(result.arrays['Lambda'].real.ravel()), [9, 10], atol=1e-8)

    def test_invalid_input(self):
        for value in ['', '1 2\n3', 'nan', 'inf', 'hello']:
            with self.assertRaises(MatrixError): parse_matrix(value)
        with self.assertRaises(MatrixError): OPERATIONS['Trị riêng'].execute(DenseMatrix([[1, 2]]))
        with self.assertRaises(MatrixError): OPERATIONS['A + B'].execute(DenseMatrix([[1]]), DenseMatrix([[1, 2]]))
        with self.assertRaises(Exception):
            OPERATIONS['Giải hệ AX = B'].execute(DenseMatrix([[1, 1], [1, 1]]), DenseMatrix([[1], [2]]))

    def test_operations(self):
        a = DenseMatrix([[4, 1], [1, 3]])
        for name in ['A + B', 'A − B', 'A × B', 'Chuyển vị', 'Nghịch đảo', 'Giả nghịch đảo', 'Thống kê']:
            result = OPERATIONS[name].execute(a, a)
            self.assertTrue(result.arrays or result.metrics)
        inv = OPERATIONS['Nghịch đảo'].execute(a).arrays['Kết quả']
        np.testing.assert_allclose(a.data @ inv, np.eye(2), atol=1e-12)

    def test_storage_roundtrip(self):
        a = DenseMatrix([[1+2j, 3], [0, 4-1j]])
        b = SparseMatrix(a.data)
        with tempfile.TemporaryDirectory() as directory:
            for ext, matrix in [('csv', a), ('mtx', b), ('npz', b)]:
                path = Path(directory) / ('data.' + ext)
                Files.save(path, matrix.data)
                np.testing.assert_allclose(Files.load(path).dense(), matrix.dense())
            path = Path(directory) / 'session.matrixlab'
            Files.save_session(path, {'A': a, 'B': b}, 'SVD')
            loaded, name = Files.load_session(path)
            self.assertEqual(name, 'SVD')
            self.assertIsInstance(loaded['B'], SparseMatrix)
            np.testing.assert_allclose(loaded['A'].data, a.data)

    def test_no_large_densification(self):
        with self.assertRaises(MatrixError): SparseMatrix(sparse.eye(2000)).dense()


if __name__ == '__main__': unittest.main()
