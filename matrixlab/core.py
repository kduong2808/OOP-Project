from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import warnings
import numpy as np
from scipy import linalg, sparse
from scipy.sparse import linalg as spla


# Same codes and record fields as the web app (dist/python/errors.py, dist/lab/solver.js).
ERROR_CODES = {
    'INVALID_INPUT': ('input', True),
    'INVALID_FILE': ('input', True),
    'SINGULAR_SYSTEM': ('numeric', True),
    'NOT_POSITIVE_DEFINITE': ('numeric', True),
    'NOT_CONVERGED': ('numeric', True),
    'OUT_OF_RANGE': ('numeric', True),
    'BUDGET_EXCEEDED': ('resource', True),
    'INTERNAL': ('internal', False),
}


class MatrixError(ValueError):
    def __init__(self, message, code='INVALID_INPUT', **data):
        super().__init__(message)
        self.code = code
        self.data = data


def error_record(error, source='desktop'):
    code = (error.code if isinstance(error, MatrixError)
            else 'SINGULAR_SYSTEM' if isinstance(error, np.linalg.LinAlgError)
            else 'OUT_OF_RANGE' if isinstance(error, (FloatingPointError, OverflowError))
            else 'INVALID_INPUT' if isinstance(error, (ValueError, TypeError, KeyError)) else 'INTERNAL')
    kind, recoverable = ERROR_CODES[code]
    return {'code': code, 'kind': kind, 'source': source, 'recoverable': recoverable,
            'message': str(error), 'data': getattr(error, 'data', {})}


class Matrix(ABC):
    @property
    @abstractmethod
    def data(self): ...

    @property
    def shape(self):
        return self.data.shape

    def dense(self):
        if np.prod(self.shape) > 1_000_000:
            raise MatrixError('Ma trận quá lớn để chuyển sang dạng đặc (tối đa 1 triệu ô).', 'BUDGET_EXCEEDED')
        return self.data.toarray() if sparse.issparse(self.data) else self.data.copy()


class DenseMatrix(Matrix):
    def __init__(self, values):
        a = np.array(values, dtype=complex, copy=True)
        if a.ndim != 2 or min(a.shape) == 0 or not np.isfinite(a).all():
            raise MatrixError('Ma trận phải là bảng số hữu hạn, không rỗng.')
        self._data = np.real_if_close(a)
        self._data.flags.writeable = False

    @property
    def data(self):
        return self._data


class SparseMatrix(Matrix):
    def __init__(self, values):
        a = sparse.csr_matrix(values, copy=True)
        a.sum_duplicates()
        a.eliminate_zeros()
        if min(a.shape) == 0 or not np.isfinite(a.data).all():
            raise MatrixError('Ma trận thưa phải có kích thước dương và dữ liệu hữu hạn.')
        self._data = a

    @property
    def data(self):
        return self._data.copy()


def parse_matrix(text: str) -> DenseMatrix:
    try:
        rows = [[complex(x.replace('i', 'j')) for x in row.replace(',', ' ').split()]
                for row in text.strip().splitlines() if row.strip()]
        return DenseMatrix(rows)
    except (ValueError, TypeError) as exc:
        raise MatrixError('Mỗi dòng là một hàng; các số cách nhau bằng dấu cách hoặc dấu phẩy. Các hàng phải dài bằng nhau.') from exc


def relative_error(actual, expected):
    norm = spla.norm if sparse.issparse(expected) else linalg.norm
    denominator = float(norm(expected))
    return float(norm(actual - expected) / (denominator if denominator else 1.0))


@dataclass
class CalculationResult:
    title: str
    arrays: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    explanation: str = ''
    warnings: list[str] = field(default_factory=list)


class MatrixOperation(ABC):
    @abstractmethod
    def execute(self, a: Matrix, b: Matrix | None = None, k=6) -> CalculationResult: ...


class DecompositionOperation(MatrixOperation):
    def __init__(self, kind):
        self.kind = kind

    def execute(self, a, b=None, k=6):
        x = a.dense()
        r = CalculationResult(self.kind)
        if self.kind == 'LU':
            p, low, up = linalg.lu(x)
            r.arrays = {'P': p, 'L': low, 'U': up}
            reconstructed = p @ low @ up
            r.explanation = 'A = P L U. P biểu diễn hoán vị hàng; L tam giác dưới; U tam giác trên.'
        elif self.kind == 'QR':
            q, upper = linalg.qr(x, mode='economic')
            r.arrays = {'Q': q, 'R': upper}
            reconstructed = q @ upper
            r.metrics['Sai số trực chuẩn'] = relative_error(q.conj().T @ q, np.eye(q.shape[1]))
            r.explanation = 'A = Q R; QᴴQ = I. Dùng QR rút gọn cho cả ma trận chữ nhật.'
        else:
            u, s, vh = linalg.svd(x, full_matrices=False)
            r.arrays = {'U': u, 'Sigma': np.diag(s), 'VH': vh, 'Singular values': s[:, None]}
            reconstructed = (u * s) @ vh
            r.explanation = 'A = U Σ Vᴴ. Các giá trị kỳ dị được sắp giảm dần. H là chuyển vị liên hợp.'
        r.metrics['Sai số tái tạo tương đối'] = relative_error(reconstructed, x)
        return r


class EigenOperation(MatrixOperation):
    def execute(self, a, b=None, k=6):
        if a.shape[0] != a.shape[1]:
            raise MatrixError('Trị riêng yêu cầu ma trận vuông.')
        x = a.data
        if isinstance(a, SparseMatrix) and a.shape[0] > 3:
            k = min(k, a.shape[0] - 2)
            values, vectors = spla.eigs(x.astype(complex), k=k, which='LM', tol=1e-10)
            note = f'{k} trị riêng có môđun lớn nhất (bài toán thưa, kết quả một phần).'
        else:
            values, vectors = linalg.eig(a.dense())
            note = 'Mỗi cột của V là vector riêng ứng với một trị riêng λ. A V ≈ V diag(λ).'
        residual = relative_error(x @ vectors, vectors * values)
        return CalculationResult('Trị riêng', {'Lambda': values[:, None], 'V': vectors},
                                 {'Sai số phần dư': residual}, note)


class SolveOperation(MatrixOperation):
    def __init__(self, least_squares=False):
        self.least_squares = least_squares

    def execute(self, a, b=None, k=6):
        if b is None or b.shape[0] != a.shape[0]:
            raise MatrixError('B phải có cùng số hàng với A.')
        rhs = b.dense()
        x = a.data
        notes = []
        if self.least_squares:
            if isinstance(a, SparseMatrix):
                solutions = [spla.lsqr(x, rhs[:, i], atol=1e-12, btol=1e-12) for i in range(rhs.shape[1])]
                result = np.column_stack([s[0] for s in solutions])
                if any(s[1] not in (0, 1, 2, 4, 5) for s in solutions):
                    notes.append('Bộ giải bình phương tối thiểu chưa hội tụ đến độ chính xác yêu cầu.')
            else:
                result, _, rank, _ = linalg.lstsq(x, rhs)
                if rank < min(x.shape):
                    notes.append('Ma trận thiếu hạng; trả về nghiệm bình phương tối thiểu có chuẩn nhỏ nhất.')
        else:
            if a.shape[0] != a.shape[1]:
                raise MatrixError('Giải hệ trực tiếp yêu cầu A vuông. Hãy chọn Bình phương tối thiểu cho hệ chữ nhật.')
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                try:
                    result = spla.spsolve(x.tocsc(), rhs) if sparse.issparse(x) else linalg.solve(x, rhs)
                except np.linalg.LinAlgError as exc:
                    raise MatrixError('Hệ suy biến hoặc không thể tìm được nghiệm hữu hạn.', 'SINGULAR_SYSTEM') from exc
                notes.extend(str(w.message) for w in caught)
            result = np.asarray(result).reshape(a.shape[1], -1)
            if not np.isfinite(result).all():
                raise MatrixError('Hệ suy biến hoặc không thể tìm được nghiệm hữu hạn.', 'SINGULAR_SYSTEM')
        return CalculationResult('Bình phương tối thiểu' if self.least_squares else 'Giải hệ',
                                 {'X': result}, {'Sai số phần dư tương đối': relative_error(x @ result, rhs)},
                                 'A X ≈ B. Với bình phương tối thiểu, phần dư có thể khác 0 ngay cả khi giải đúng.', notes)


class BasicOperation(MatrixOperation):
    def __init__(self, kind):
        self.kind = kind

    def execute(self, a, b=None, k=6):
        x = a.data
        if self.kind in ('A + B', 'A − B', 'A × B'):
            if b is None:
                raise MatrixError('Phép toán yêu cầu ma trận B.')
            y = b.data
            if self.kind != 'A × B' and a.shape != b.shape:
                raise MatrixError('A và B phải có cùng kích thước.')
            if self.kind == 'A × B' and a.shape[1] != b.shape[0]:
                raise MatrixError('Số cột A phải bằng số hàng B.')
            value = x @ y if self.kind == 'A × B' else x + y if self.kind == 'A + B' else x - y
        elif self.kind == 'Chuyển vị':
            value = x.T
        elif self.kind == 'Giả nghịch đảo':
            value = linalg.pinv(a.dense())
        elif self.kind == 'Nghịch đảo':
            if a.shape[0] != a.shape[1]:
                raise MatrixError('Nghịch đảo yêu cầu ma trận vuông.')
            value = linalg.inv(a.dense())
        else:
            dense = a.dense()
            metrics = {'Hạng': int(np.linalg.matrix_rank(dense)), 'Chuẩn Frobenius': float(linalg.norm(dense)),
                       'Số điều kiện (2-norm)': float(np.linalg.cond(dense))}
            if a.shape[0] == a.shape[1]:
                metrics['Định thức'] = linalg.det(dense)
            return CalculationResult('Thống kê', metrics=metrics,
                                     explanation='Số điều kiện lớn cho biết nghiệm có thể nhạy với sai số đầu vào.')
        return CalculationResult(self.kind, {'Kết quả': value})


OPERATIONS = {name: DecompositionOperation(name) for name in ('LU', 'QR', 'SVD')}
OPERATIONS.update({'Trị riêng': EigenOperation(), 'Giải hệ AX = B': SolveOperation(),
                   'Bình phương tối thiểu': SolveOperation(True)})
OPERATIONS.update({name: BasicOperation(name) for name in
                   ('A + B', 'A − B', 'A × B', 'Chuyển vị', 'Nghịch đảo', 'Giả nghịch đảo', 'Thống kê')})
