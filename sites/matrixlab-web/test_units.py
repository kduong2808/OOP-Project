"""Unit tests of the calculator classes (cases U01-U12 of the report).

Each case builds one object, calls one of its methods and compares the result. Nothing here
goes through the bridge, a file or the lab, so a failure points at a single class.
"""
from dataclasses import FrozenInstanceError
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'dist'/'python'))
from algorithms import HouseholderReflector, PivotedLU, RowPermutation, cholesky_lower, qr_householder
from errors import NotPositiveDefiniteError
from jacobi import SingularSpectrum, TruncatedSVD
from matrix_files import Matrix

EPS = 1e-12


def random_matrix(rows, columns, imaginary=0):
    generator = np.random.default_rng(42)
    return generator.normal(size=(rows, columns)) + imaginary*generator.normal(size=(rows, columns))


class RowPermutationTests(unittest.TestCase):
    def test_u01_apply_matches_the_permutation_matrix(self):
        # Arrange
        order = [2, 0, 3, 1]
        rhs = random_matrix(4, 2)
        permutation = RowPermutation(order)
        # Act
        moved = permutation.apply(rhs)
        restored = permutation.inverse_matrix() @ moved
        # Assert
        np.testing.assert_array_equal(moved, rhs[order])
        np.testing.assert_array_equal(restored, rhs)

    def test_u02_sign_counts_row_swaps(self):
        # One representative per class: no swap, one swap, two swaps, three swaps.
        for order, expected in (([0, 1, 2], 1), ([1, 0, 2], -1), ([1, 2, 0], 1), ([1, 2, 3, 0], -1)):
            with self.subTest(order=order):
                self.assertEqual(RowPermutation(order).sign(), expected)

    def test_u03_rejects_an_order_that_is_not_a_permutation(self):
        RowPermutation([0])  # smallest valid order
        for order in ([0, 0], [1, 2], [-1, 0], [0.0, 1.0], [[0, 1]]):
            with self.subTest(order=order), self.assertRaises(ValueError):
                RowPermutation(order)


class HouseholderReflectorTests(unittest.TestCase):
    def test_u04_reflection_clears_the_column_and_keeps_its_length(self):
        for imaginary in (0, 1j):
            with self.subTest(imaginary=imaginary):
                # Arrange
                block = random_matrix(5, 3, imaginary)
                reflector = HouseholderReflector(0, block[:, 0])
                # Act
                once = block.copy()
                reflector.apply_left(once)
                twice = once.copy()
                reflector.apply_left(twice)
                # Assert
                np.testing.assert_allclose(once[1:, 0], 0, atol=EPS)
                self.assertAlmostEqual(abs(once[0, 0]), np.linalg.norm(block[:, 0]), delta=EPS)
                np.testing.assert_allclose(twice, block, atol=EPS)

    def test_u05_zero_vector_is_the_boundary(self):
        HouseholderReflector(0, np.array([1e-300, 0.0]))
        with self.assertRaises(ValueError):
            HouseholderReflector(0, np.zeros(2))


class PivotedLUTests(unittest.TestCase):
    def test_u06_factors_have_the_required_form(self):
        for shape in ((4, 4), (5, 3), (3, 5)):
            with self.subTest(shape=shape):
                a = random_matrix(*shape)
                factors = PivotedLU(a)
                np.testing.assert_allclose(factors.lower @ factors.upper, factors.permutation.apply(a), atol=EPS)
                self.assertLessEqual(np.abs(factors.lower).max(), 1)
                np.testing.assert_array_equal(factors.upper, np.triu(factors.upper))
                with self.assertRaises(ValueError):
                    factors.upper[0, 0] = 1

    def test_u07_one_factorization_solves_many_right_sides(self):
        a, expected = random_matrix(6, 6), random_matrix(6, 3)
        factors = PivotedLU(a)
        np.testing.assert_allclose(factors.solve(a @ expected), expected, atol=1e-11)
        np.testing.assert_allclose(factors.solve(a @ expected[:, 0]), expected[:, 0], atol=1e-11)

    def test_u08_determinant_keeps_the_sign_of_the_swaps(self):
        self.assertAlmostEqual(PivotedLU([[0.0, 2], [3, 4]]).determinant(), -6, delta=EPS)
        self.assertAlmostEqual(PivotedLU([[4.0, 1], [1, 3]]).determinant(), 11, delta=EPS)
        with self.assertRaises(ValueError):
            PivotedLU(np.ones((2, 3))).determinant()


class FactorizationTests(unittest.TestCase):
    def test_u09_householder_qr_for_tall_wide_and_complex(self):
        for a in (random_matrix(6, 3), random_matrix(3, 6), random_matrix(5, 5, 1j)):
            with self.subTest(shape=a.shape, kind=a.dtype.kind):
                q, r = qr_householder(a)
                np.testing.assert_allclose(q @ r, a, atol=EPS)
                np.testing.assert_allclose(q.conj().T @ q, np.eye(q.shape[1]), atol=EPS)
                np.testing.assert_array_equal(r, np.triu(r))

    def test_u10_cholesky_stops_at_the_first_bad_pivot(self):
        np.testing.assert_allclose(cholesky_lower([[4, 2], [2, 3]]), [[2, 0], [1, np.sqrt(2)]], atol=EPS)
        cholesky_lower([[1, 1], [1, 1 + 1e-9]])
        with self.assertRaises(NotPositiveDefiniteError) as caught:
            cholesky_lower([[1, 1], [1, 1]])  # second pivot is exactly 0
        self.assertEqual(caught.exception.data, {"column": 2})


class SingularValueTests(unittest.TestCase):
    def test_u11_rank_threshold_and_minimum_norm_solution(self):
        threshold = 3*np.finfo(float).eps  # relative, for a 3 x 3 matrix
        self.assertEqual(SingularSpectrum([1, 0.5, threshold], (3, 3)).rank, 2)
        self.assertEqual(SingularSpectrum([1, 0.5, 2*threshold], (3, 3)).rank, 3)
        for bad in ([1, 2, 3], [1, 0.5, -0.1], [1, 0.5], [1, np.nan, 0]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                SingularSpectrum(bad, (3, 3))
        factors = TruncatedSVD(np.ones((2, 2)))
        np.testing.assert_allclose(factors.solve(np.array([2.0, 2.0])), [1, 1], atol=EPS)
        np.testing.assert_allclose(factors.pseudoinverse(), np.full((2, 2), 0.25), atol=EPS)


class MatrixTests(unittest.TestCase):
    def test_u12_coordinates_stay_inside_the_shape(self):
        matrix = Matrix.parse("A", "2 3\n2 3 5\n1 1 1\n1 1 2", True)  # (2, 3) is the last cell
        np.testing.assert_array_equal(matrix.dense(), [[3, 0, 0], [0, 0, 5]])
        self.assertEqual(matrix.nnz, 2)
        for source in ("2 3\n3 1 5", "2 3\n1 4 5", "2 3\n0 1 5", "2 3\n1 1 nan"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                Matrix.parse("A", source, True)
        with self.assertRaises(FrozenInstanceError):
            matrix.shape = (9, 9)


if __name__ == "__main__":
    unittest.main()
