"""Direct matrix factorizations shared by desktop and browser."""

import numpy as np

from errors import NotPositiveDefiniteError, SingularSystemError


def lu(a, *, trace=True, capture=None):
    a = np.asarray(a, dtype=complex if np.iscomplexobj(a) else float)
    m,n = a.shape
    r = min(m,n)
    u = a.copy()
    l = np.eye(m,r,dtype=a.dtype)
    perm = np.arange(m)
    steps = []
    if capture is not None:
        capture("Ma trận ban đầu", u)
    for j in range(r):
        p = j + np.argmax(abs(u[j:,j]))
        if u[p,j] == 0:
            continue
        if p != j:
            u[[p,j]] = u[[j,p]]
            l[[p,j],:j] = l[[j,p],:j]
            perm[[p,j]] = perm[[j,p]]
            if trace:
                steps.append(f"Đổi hàng {j+1} và {p+1}.")
            if capture is not None:
                capture(f"Đổi hàng {j+1} và {p+1}", u)
        if j+1<m:
            l[j+1:,j] = u[j+1:,j]/u[j,j]
            u[j+1:,j+1:] -= l[j+1:,j,None]*u[j,j+1:]
            u[j+1:,j] = 0
        if trace:
            steps.append(f"Cột {j+1}: dùng pivot hàng {j+1} và khử các phần tử bên dưới.")
        if capture is not None:
            capture(f"Pivot ở cột {j+1} và khử bên dưới", u)
    if capture is not None:
        capture("Ma trận U sau phân rã", u[:r])
        capture("Các hệ số khử trong ma trận L", l)
    return perm,l,u[:r],steps


class HouseholderReflector:
    """Compact H = I - 2vvᴴ acting on the trailing rows of a matrix."""

    def __init__(self, column, tail):
        vector = tail.copy()
        scale = np.max(np.abs(vector))
        if scale == 0:
            raise ValueError('Vector phản xạ phải khác 0.')
        vector /= scale
        phase = vector[0] / abs(vector[0]) if vector[0] else 1
        vector[0] += phase * np.sqrt(np.vdot(vector, vector).real)
        self._v = vector / np.sqrt(np.vdot(vector, vector).real)
        self._column = column

    def apply_left(self, matrix):
        block = matrix[self._column:]
        block -= 2 * np.outer(self._v, self._v.conj() @ block)


def qr_householder(a, *, capture=None):
    """Reduced QR with explicit complex Householder reflections."""
    upper = np.array(a, dtype=complex if np.iscomplexobj(a) else float, copy=True)
    rows, columns = upper.shape
    reflectors = []
    if capture is not None:
        capture("Ma trận ban đầu", upper)
    for col in range(min(rows, columns)):
        tail = upper[col:, col]
        if tail.any():
            reflector = HouseholderReflector(col, tail)
            reflector.apply_left(upper[:, col:])
            reflectors.append(reflector)
            if capture is not None:
                capture(f"Phản xạ Householder để khử dưới đường chéo ở cột {col + 1}", upper)
    rank = min(rows, columns)
    q = np.eye(rows, rank, dtype=upper.dtype)
    for reflector in reversed(reflectors):
        reflector.apply_left(q)
    r = np.triu(upper[:rank, :])
    if capture is not None:
        capture("Ma trận tam giác R", r)
        capture("Ma trận Q từ các phản xạ Householder", q)
    return q, r


def cholesky_lower(a, *, capture=None):
    """Compute the lower Cholesky factor by the column recurrence."""
    a = np.asarray(a, dtype=complex if np.iscomplexobj(a) else float)
    scale = np.max(np.abs(a), initial=0.)
    if a.shape[0] != a.shape[1] or not np.allclose(a, a.conj().T, rtol=1e-12, atol=1e-14*scale):
        raise ValueError('Cholesky yêu cầu ma trận Hermitian vuông.')
    lower = np.zeros_like(a)
    if capture is not None:
        capture("Ma trận Hermitian ban đầu", a)
    for row in range(a.shape[0]):
        diagonal = a[row, row] - np.vdot(lower[row, :row], lower[row, :row])
        if abs(np.imag(diagonal)) > 1e-12*scale or np.real(diagonal) <= 0:
            raise NotPositiveDefiniteError('Cholesky yêu cầu ma trận xác định dương.', column=row + 1)
        lower[row, row] = np.sqrt(np.real(diagonal))
        for col in range(row + 1, a.shape[0]):
            lower[col, row] = (a[col, row] - lower[col, :row] @ lower[row, :row].conj()) / lower[row, row]
        if capture is not None:
            capture(f"Tính đường chéo dương và các phần tử của cột {row + 1} trong L", lower)
    return lower


class RowPermutation:
    """Row ordering from pivot selection, shared by reconstruction and det(A)."""

    def __init__(self, order):
        order = np.asarray(order)
        if order.ndim != 1 or not np.issubdtype(order.dtype, np.integer) or not np.array_equal(np.sort(order), np.arange(order.size)):
            raise ValueError('Invalid row permutation.')
        self._order = order.copy()

    def apply(self, rhs):
        return rhs[self._order]

    def inverse_matrix(self):
        n = len(self._order)
        if n*n > 1_000_000:
            raise ValueError('Ma trận hoán vị P vượt giới hạn một triệu ô.')
        return np.eye(n)[self._order].T

    def sign(self):
        visited = set()
        cycles = 0
        for start in range(len(self._order)):
            if start not in visited:
                cycles += 1
                index = start
                while index not in visited:
                    visited.add(index)
                    index = self._order[index]
        return (-1) ** (len(self._order) - cycles)


class PivotedLU:
    """Store a single PA=LU factorization for repeated right-hand sides."""

    def __init__(self, values, *, capture=None):
        values = np.asarray(values)
        order, self.lower, self.upper, _ = lu(values, trace=False, capture=capture)
        self.permutation = RowPermutation(order)
        self._shape = values.shape
        self._tolerance = np.finfo(float).eps * max(values.shape) * np.max(np.abs(values))
        self.lower.flags.writeable = False
        self.upper.flags.writeable = False

    def solve(self, rhs, *, capture=None):
        rhs = np.asarray(rhs)
        size, cols = self._shape
        if size != cols or rhs.ndim not in (1, 2) or rhs.shape[0] != size:
            raise ValueError('Giải hệ yêu cầu A vuông và B cùng số hàng.')
        if np.any(np.abs(np.diag(self.upper)) <= self._tolerance):
            raise SingularSystemError('Hệ suy biến hoặc gần suy biến.')
        rhs = self.permutation.apply(rhs)
        if capture is not None:
            capture("Hoán vị các hàng của B để được PB", rhs)
        middle = np.zeros_like(rhs, dtype=np.result_type(rhs, self.upper))
        solution = np.zeros_like(middle)
        for row in range(size):
            middle[row] = rhs[row] - self.lower[row, :row] @ middle[:row]
        if capture is not None:
            capture("Thế tiến để giải LY = PB", middle)
        for row in range(size - 1, -1, -1):
            solution[row] = (middle[row] - self.upper[row, row + 1:] @ solution[row + 1:]) / self.upper[row, row]
        if capture is not None:
            capture("Thế lùi để giải UX = Y", solution)
        return solution

    def determinant(self):
        if self._shape[0] != self._shape[1]:
            raise ValueError('Định thức yêu cầu A vuông.')
        return self.permutation.sign() * np.prod(np.diag(self.upper))


def solve_lu(a, b, *, capture=None):
    return PivotedLU(a, capture=capture).solve(b, capture=capture)


def lu_partial_pivot(values):
    if values.shape[0]**2 > 1_000_000:
        raise ValueError('Ma trận hoán vị P vượt giới hạn một triệu ô.')
    factors = PivotedLU(values)
    return factors.permutation.inverse_matrix(), factors.lower, factors.upper


def determinant(values):
    return PivotedLU(values).determinant()
