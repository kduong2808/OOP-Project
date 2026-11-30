"""Economy SVD by cyclic one-sided Jacobi rotations (complex or real)."""
import numpy as np


def _complete_basis(columns, first):
    """Complete the left singular basis for exact zero singular values."""
    candidate = 0
    for index in range(first, columns.shape[1]):
        while candidate < columns.shape[0]:
            vector = np.zeros(columns.shape[0], dtype=columns.dtype)
            vector[candidate] = 1
            candidate += 1
            previous = columns[:, :index]
            for _ in range(2):
                vector -= previous @ (previous.conj().T @ vector)
            length = np.linalg.norm(vector)
            if length > np.sqrt(np.finfo(float).eps):
                columns[:, index] = vector / length
                break
        else:
            raise ValueError('Không hoàn tất được cơ sở trực chuẩn.')


def jacobi_svd(values):
    """Return U, s, Vᴴ. Scale the input before forming column inner products."""
    a = np.asarray(values)
    rows, cols = a.shape
    if cols > rows:
        u, s, vh = jacobi_svd(a.conj().T)
        return vh.conj().T, s, u.conj().T
    work = np.array(a, dtype=complex if np.iscomplexobj(a) else float, copy=True)
    peak = float(np.max(np.abs(work)))
    v = np.eye(cols, dtype=work.dtype)
    if peak == 0:
        return np.eye(rows, cols, dtype=work.dtype), np.zeros(cols), v
    work /= peak
    eps = np.finfo(float).eps
    # Round-robin pairing visits each pair once per sweep. Disjoint pairs
    # can rotate together without altering each other's column products.
    ring = list(range(cols + cols % 2))
    rounds = []
    for _ in range(len(ring) - 1):
        pairs = [(p,q) for p,q in zip(ring[:len(ring)//2], reversed(ring[len(ring)//2:])) if max(p,q)<cols]
        if pairs:
            rounds.append(np.asarray(pairs).T)
        ring = [ring[0], ring[-1], *ring[1:-1]]
    for _ in range(80):
        changed = False
        for p,q in rounds:
            x,y = work[:,p], work[:,q]
            xx = np.einsum('ij,ij->j', x.conj(), x).real
            yy = np.einsum('ij,ij->j', y.conj(), y).real
            cross = np.einsum('ij,ij->j', x.conj(), y)
            magnitude = np.abs(cross)
            active = ((np.minimum(xx, yy) > np.finfo(float).tiny)
                      & (magnitude > 8*eps*np.sqrt(xx)*np.sqrt(yy)))
            if not active.any():
                continue
            p,q = p[active], q[active]
            difference = (yy[active]-xx[active])/2
            magnitude = magnitude[active]
            tangent = np.copysign(magnitude/(abs(difference)+np.hypot(difference,magnitude)), difference)
            cosine = 1/np.hypot(1,tangent)
            sine = cosine*tangent
            phase = cross[active].conj()/magnitude
            for block in (work,v):
                left, right = block[:,p], block[:,q]*phase
                block[:,p] = cosine*left-sine*right
                block[:,q] = sine*left+cosine*right
            changed = True
        if not changed:
            break
    else:
        raise ValueError('SVD Jacobi chưa hội tụ sau 80 lượt quét.')
    column_peaks = np.max(np.abs(work), axis=0)
    lengths = np.linalg.norm(work / np.where(column_peaks > 0, column_peaks, 1), axis=0) * column_peaks
    order = np.argsort(-lengths, kind='stable')
    s = lengths[order]
    u = work[:,order]
    positive = int(np.count_nonzero(s > 0))
    u[:,:positive] /= s[:positive]
    _complete_basis(u,positive)
    return u, s*peak, v[:,order].conj().T


class SingularSpectrum:
    """Rank and retained components under the same relative threshold."""

    def __init__(self, singular, shape):
        values = np.asarray(singular)
        if values.shape != (min(shape),) or not values.size or not np.isfinite(values).all():
            raise ValueError('Phổ kỳ dị không khớp kích thước hoặc không hữu hạn.')
        if np.any(values < 0) or np.any(values[1:] > values[:-1]):
            raise ValueError('Giá trị kỳ dị phải không âm và giảm dần.')
        relative = values / values[0] if values[0] else values
        self._keep = relative > np.finfo(float).eps * max(shape)

    @property
    def rank(self):
        return int(self._keep.sum())

    def retained(self):
        return self._keep.copy()


def numerical_rank(singular, shape):
    return SingularSpectrum(singular, shape).rank


class TruncatedSVD:
    """The non-null singular subspaces used for minimum-norm solutions."""

    def __init__(self, values):
        u, singular, vh = jacobi_svd(values)
        self.spectrum = SingularSpectrum(singular, values.shape)
        keep = self.spectrum.retained()
        self._left = u[:, keep].conj().T
        self._right = vh[keep].conj().T
        self._singular = singular[keep]

    def solve(self, rhs):
        scale = self._singular.reshape((-1,) + (1,) * (rhs.ndim - 1))
        return self._right @ ((self._left @ rhs) / scale)

    def pseudoinverse(self):
        return (self._right / self._singular) @ self._left


def svd_least_squares(values, rhs):
    factors = TruncatedSVD(values)
    return factors.solve(rhs), factors.spectrum.rank


def pseudoinverse(values):
    return TruncatedSVD(values).pseudoinverse()
