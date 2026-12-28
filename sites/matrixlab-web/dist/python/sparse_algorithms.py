"""Sparse row factorization and triangular solution shared by both apps."""
import numpy as np
from scipy import sparse

from errors import BudgetExceededError, SingularSystemError

MAX_OUTPUT = 400_000


def _check_budget(amount, message):
    if amount > MAX_OUTPUT:
        raise BudgetExceededError(message + " Giới hạn 400.000 giá trị.", limit=MAX_OUTPUT)


def row_maps(a):
    rows = [dict(zip(a.indices[left:right], a.data[left:right]))
            for left, right in zip(a.indptr, a.indptr[1:])]
    columns = [set() for _ in range(a.shape[1])]
    for index, row in enumerate(rows):
        for col in row:
            columns[col].add(index)
    return rows, columns


def from_rows(rows, shape, dtype):
    indices = np.fromiter((col for row in rows for col in row), dtype=np.int32)
    data = np.fromiter((value for row in rows for value in row.values()), dtype=dtype)
    indptr = np.zeros(shape[0] + 1, dtype=np.int32)
    indptr[1:] = np.cumsum([len(row) for row in rows], dtype=np.int32)
    return sparse.csr_matrix((data, indices, indptr), shape=shape)


def sparse_lu(a):
    """Factor CSR data with row pivoting and bounded fill."""
    a = a.tocsr(copy=True)
    a.sum_duplicates()
    a.eliminate_zeros()
    m, n = a.shape
    rank_limit = min(m, n)
    rows, columns = row_maps(a)
    coefficients = [{} for _ in range(m)]
    order = list(range(m))
    positions = list(range(m))
    size, updates, lower_nnz = a.nnz, 0, rank_limit
    _check_budget(size + lower_nnz, "LU thưa vượt ngân sách lưu trữ.")
    for col in range(rank_limit):
        candidates = [row for row in columns[col] if positions[row] >= col]
        if not candidates:
            continue
        pivot = max(candidates, key=lambda row: (abs(rows[row][col]), -positions[row]))
        replaced, previous = order[col], positions[pivot]
        order[col], order[previous] = pivot, replaced
        positions[pivot], positions[replaced] = col, previous
        diagonal = rows[pivot][col]
        trailing = [(j, value) for j, value in rows[pivot].items() if j > col]
        for row in candidates:
            if row == pivot:
                continue
            updates += len(trailing) + 1
            if updates > 1_000_000:
                raise BudgetExceededError("LU thưa tạo quá nhiều bước khử cho trình duyệt.", limit=1_000_000)
            values = rows[row]
            multiplier = values.pop(col) / diagonal
            size -= 1
            if multiplier:
                coefficients[row][col] = multiplier
                lower_nnz += 1
            columns[col].remove(row)
            for j, value in trailing:
                existing = j in values
                entry = values.get(j, 0) - multiplier * value
                if entry:
                    values[j] = entry
                    if not existing:
                        size += 1
                        columns[j].add(row)
                elif existing:
                    size -= 1
                    del values[j]
                    columns[j].remove(row)
            _check_budget(size + lower_nnz, "LU thưa tạo quá nhiều phần tử khác 0.")
    lower_rows = [coefficients[row] for row in order]
    for i in range(rank_limit):
        lower_rows[i][i] = 1
    left = from_rows(lower_rows, (m, rank_limit), a.dtype)
    right = from_rows([rows[row] for row in order[:rank_limit]], (rank_limit, n), a.dtype)
    p = np.array(order)
    return p, left, right


def solve_sparse_lu(values, rhs):
    if values.shape[0] != values.shape[1] or rhs.shape[0] != values.shape[0]:
        raise ValueError('Giải hệ yêu cầu A vuông và B cùng số hàng.')
    _check_budget(rhs.size, 'Hệ có quá nhiều giá trị ở vế phải.')
    dtype = np.result_type(values.dtype, rhs.dtype, np.float64)
    permutation, lower, upper = sparse_lu(values.astype(dtype))
    diagonal = upper.diagonal()
    tolerance = np.finfo(float).eps * len(diagonal) * np.max(np.abs(values.data), initial=0)
    if np.any(np.abs(diagonal) <= tolerance):
        raise SingularSystemError('Hệ suy biến hoặc gần suy biến.')
    solution = np.asarray(rhs[permutation], dtype=dtype).copy()
    for row in range(len(diagonal)):
        start, end = lower.indptr[row:row+2]
        columns = lower.indices[start:end]
        keep = columns < row
        solution[row] -= lower.data[start:end][keep] @ solution[columns[keep]]
    for row in range(len(diagonal)-1, -1, -1):
        start, end = upper.indptr[row:row+2]
        columns = upper.indices[start:end]
        keep = columns > row
        solution[row] -= upper.data[start:end][keep] @ solution[columns[keep]]
        solution[row] /= diagonal[row]
    return solution
