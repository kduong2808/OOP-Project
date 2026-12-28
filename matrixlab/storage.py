import json
from pathlib import Path
import numpy as np
from scipy import sparse, io
from .core import DenseMatrix, SparseMatrix, MatrixError


class MatrixFileService:
    @staticmethod
    def load(path):
        suffix = Path(path).suffix.lower()
        if suffix == '.npz':
            return SparseMatrix(sparse.load_npz(path))
        if suffix == '.mtx':
            value = io.mmread(path, spmatrix=True)
            return SparseMatrix(value) if sparse.issparse(value) else DenseMatrix(value)
        return DenseMatrix(np.loadtxt(path, delimiter=',' if suffix == '.csv' else None, dtype=complex, ndmin=2))

    @staticmethod
    def save(path, value):
        suffix = Path(path).suffix.lower()
        if suffix == '.mtx':
            io.mmwrite(path, value)
        elif suffix == '.npz':
            sparse.save_npz(path, sparse.csr_matrix(value))
        else:
            if sparse.issparse(value):
                if np.prod(value.shape) > 1_000_000:
                    raise MatrixError('Hãy xuất NPZ hoặc Matrix Market cho ma trận thưa lớn.')
                value = value.toarray()
            np.savetxt(path, np.atleast_2d(value), delimiter=',', fmt='%.17g')

    @staticmethod
    def encode(matrix):
        if isinstance(matrix, SparseMatrix):
            c = matrix.data.tocoo()
            return {'sparse': True, 'shape': list(c.shape), 'row': c.row.tolist(), 'col': c.col.tolist(),
                    'real': c.data.real.tolist(), 'imag': c.data.imag.tolist()}
        a = matrix.data
        return {'sparse': False, 'real': a.real.tolist(), 'imag': a.imag.tolist()}

    @staticmethod
    def decode(obj):
        values = np.array(obj['real']) + 1j * np.array(obj['imag'])
        if obj['sparse']:
            return SparseMatrix(sparse.coo_matrix((values, (obj['row'], obj['col'])), shape=obj['shape']))
        return DenseMatrix(values)

    @classmethod
    def save_session(cls, path, matrices, operation):
        payload = {'version': 1, 'operation': operation, 'matrices': {k: cls.encode(v) for k, v in matrices.items()}}
        target = Path(path)
        temp = target.with_suffix(target.suffix + '.tmp')
        temp.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        temp.replace(target)

    @classmethod
    def load_session(cls, path):
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'))
            if data.get('version') != 1:
                raise MatrixError('Phiên bản tệp phiên chưa được hỗ trợ.')
            matrices = {k: cls.decode(v) for k, v in data['matrices'].items()}
            if set(matrices) != {'A', 'B'}:
                raise MatrixError('Tệp phiên phải chứa A và B.')
            return matrices, data['operation']
        except MatrixError as exc:
            raise MatrixError(str(exc), 'INVALID_FILE') from exc
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise MatrixError('Tệp phiên thiếu trường hoặc sai kiểu dữ liệu.', 'INVALID_FILE') from exc
