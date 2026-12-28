"""Economy SVD by cyclic one-sided Jacobi rotations (complex or real)."""
import numpy as np

from errors import NotConvergedError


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
        raise NotConvergedError('SVD Jacobi chưa hội tụ sau 80 lượt quét.', sweeps=80)
    column_peaks = np.max(np.abs(work), axis=0)
    lengths = np.linalg.norm(work / np.where(column_peaks > 0, column_peaks, 1), axis=0) * column_peaks
    order = np.argsort(-lengths, kind='stable')
    s = lengths[order]
    u = work[:,order]
    positive = int(np.count_nonzero(s > 0))
    u[:,:positive] /= s[:positive]
    _complete_basis(u,positive)
    return u, s*peak, v[:,order].conj().T


def _householder_batch(a):
    """Batched Householder QR of tall (B, m, n): return reflectors and R (B, n, n)."""
    r = np.array(a, dtype=float, copy=True)
    reflectors = []
    for k in range(r.shape[2]):
        x = r[:, k:, k]
        norm = np.linalg.norm(x, axis=1)
        alpha = -np.where(x[:, 0] < 0, -1.0, 1.0) * norm
        v = x.copy()
        v[:, 0] -= alpha
        length = np.linalg.norm(v, axis=1)
        v = np.divide(v, length[:, None], out=np.zeros_like(v), where=length[:, None] > 0)
        r[:, k:, k:] -= 2 * v[:, :, None] * np.einsum('bi,bij->bj', v, r[:, k:, k:])[:, None, :]
        reflectors.append(v)
    return reflectors, np.triu(r[:, :r.shape[2], :])


def _apply_householder_batch(reflectors, small, rows):
    """Compute Q[:, :n] @ small from the stored reflectors."""
    batch, n, width = small.shape
    out = np.zeros((batch, rows, width))
    out[:, :n, :] = small
    for k in range(len(reflectors) - 1, -1, -1):
        v = reflectors[k]
        out[:, k:, :] -= 2 * v[:, :, None] * np.einsum('bi,bij->bj', v, out[:, k:, :])[:, None, :]
    return out


def jacobi_svd_batch(values, tolerance=None):
    """Economy SVD of a stack of real matrices (B, m, n) by one-sided Jacobi.

    Same rotations as jacobi_svd, applied to every matrix of the stack at
    once. Left vectors of zero singular values are left as zero columns:
    callers that rebuild U·diag(s)·Vᵀ do not need a completed basis.
    """
    a = np.asarray(values, dtype=float)
    batch, rows, cols = a.shape
    if cols > rows:
        u, s, vh = jacobi_svd_batch(a.transpose(0, 2, 1), tolerance)
        return vh.transpose(0, 2, 1), s, u.transpose(0, 2, 1)
    if rows > 2 * cols:
        # Reduce A = QR first; Jacobi then rotates short columns of R.
        reflectors, r = _householder_batch(a)
        u, s, vh = jacobi_svd_batch(r, tolerance)
        return _apply_householder_batch(reflectors, u, rows), s, vh
    peak = np.max(np.abs(a), axis=(1, 2))
    scale = np.where(peak > 0, peak, 1.0)
    # Columns are stored as rows (B, n, m) so each pair update reads contiguous memory.
    work = (a / scale[:, None, None]).transpose(0, 2, 1).copy()
    v = np.broadcast_to(np.eye(cols), (batch, cols, cols)).copy()
    eps = np.finfo(float).eps if tolerance is None else tolerance / 8
    ring = list(range(cols + cols % 2))
    rounds = []
    for _ in range(len(ring) - 1):
        pairs = [(p, q) for p, q in zip(ring[:len(ring)//2], reversed(ring[len(ring)//2:])) if max(p, q) < cols]
        if pairs:
            rounds.append(np.asarray(pairs).T)
        ring = [ring[0], ring[-1], *ring[1:-1]]
    for _ in range(80):
        changed = False
        for p, q in rounds:
            x, y = work[:, p], work[:, q]
            xx = np.einsum('bji,bji->bj', x, x)
            yy = np.einsum('bji,bji->bj', y, y)
            cross = np.einsum('bji,bji->bj', x, y)
            magnitude = np.abs(cross)
            active = ((np.minimum(xx, yy) > np.finfo(float).tiny)
                      & (magnitude > 8*eps*np.sqrt(xx)*np.sqrt(yy)))
            if not active.any():
                continue
            difference = (yy - xx) / 2
            safe = np.where(active, magnitude, 1.0)
            tangent = np.copysign(safe/(np.abs(difference)+np.hypot(difference, safe)), difference)
            tangent = np.where(active, tangent, 0.0)
            phase = np.where(cross < 0, -1.0, 1.0)[:, :, None]
            cosine = (1/np.hypot(1, tangent))[:, :, None]
            sine = cosine*tangent[:, :, None]
            for block in (work, v):
                left, right = block[:, p], block[:, q]*phase
                block[:, p] = cosine*left - sine*right
                block[:, q] = sine*left + cosine*right
            changed = True
        if not changed:
            break
    else:
        raise NotConvergedError('SVD Jacobi chưa hội tụ sau 80 lượt quét.', sweeps=80)
    work = work.transpose(0, 2, 1)
    v = v.transpose(0, 2, 1)
    lengths = np.linalg.norm(work, axis=1)
    order = np.argsort(-lengths, axis=1, kind='stable')
    s = np.take_along_axis(lengths, order, axis=1)
    u = np.take_along_axis(work, order[:, None, :], axis=2)
    v = np.take_along_axis(v, order[:, None, :], axis=2)
    u = np.divide(u, s[:, None, :], out=np.zeros_like(u), where=s[:, None, :] > 0)
    return u, s*scale[:, None], v.transpose(0, 2, 1)


def _denoise_patch_groups(image, sigma):
    """Group overlapping patches, truncate their SVDs, then combine estimates."""
    height, width, channels = image.shape
    if sigma <= 0 or min(height, width) < 2:
        return image.copy()

    # Browser-sized search, following Guo et al. (2016), Sec. III-A–C.
    side = min(8, max(2, min(height, width) // 2))
    stride = min(side, 4 if max(height, width) <= 128 else 6)
    patch_rows, patch_cols = height - side + 1, width - side + 1
    windows = np.lib.stride_tricks.sliding_window_view(image, (side, side), axis=(0, 1))
    patches = windows.transpose(0, 1, 3, 4, 2).reshape(patch_rows, patch_cols, -1)
    features = side * side * channels
    offsets = np.arange(side)[:, None] * width + np.arange(side)
    estimates = np.zeros((height * width, channels))
    weights = np.zeros(height * width)

    def reference_positions(length):
        return list(range(0, length - 1, stride)) + [length - 1]

    references = [(r, c) for r in reference_positions(patch_rows)
                  for c in reference_positions(patch_cols)]
    search_offsets = np.arange(-16, 17, 2)
    for start in range(0, len(references), 128):
        groups = []
        for row, col in references[start:start + 128]:
            # Search up to 16 pixels away on a two-pixel grid, including the reference.
            rr = row + search_offsets
            cc = col + search_offsets
            rr = rr[(rr >= 0) & (rr < patch_rows)]
            cc = cc[(cc >= 0) & (cc < patch_cols)]
            candidates = patches[rr[:, None], cc].reshape(-1, features)
            differences = candidates - patches[row, col]
            distances = np.einsum('ij,ij->i', differences, differences)
            reference = np.searchsorted(rr, row) * cc.size + np.searchsorted(cc, col)
            distances[reference] = -1
            count = min(20, candidates.shape[0])
            chosen = np.argpartition(distances, count - 1)[:count]
            origin = rr[chosen // cc.size] * width + cc[chosen % cc.size]
            groups.append((candidates[chosen], origin))

        # Some boundary groups have fewer candidates. Batch only equal-sized SVDs.
        for count in sorted({len(group) for group, _ in groups}):
            same_size = [(group, origin) for group, origin in groups if len(group) == count]
            matrices, origins = map(np.stack, zip(*same_size))
            u, singular, vh = jacobi_svd_batch(matrices, tolerance=1e-6)
            # Eq. (22) expressed as total noise energy over the samples in a group.
            tail_energy = np.cumsum(singular[:, ::-1] ** 2, axis=1)[:, ::-1]
            rank = np.maximum(1, np.count_nonzero(tail_energy > features * count * sigma**2, axis=1))
            retained = np.arange(singular.shape[1]) < rank[:, None]
            filtered = (u * (singular * retained)[:, None, :]) @ vh
            group_weight = np.maximum(1, count - rank) / count
            indices = (origins[:, :, None, None] + offsets).ravel()
            values = filtered.reshape(-1, count, side, side, channels)
            weighted_values = values * group_weight[:, None, None, None, None]
            np.add.at(estimates, indices, weighted_values.reshape(-1, channels))
            pixel_weights = np.broadcast_to(group_weight[:, None, None, None], values.shape[:-1])
            np.add.at(weights, indices, pixel_weights.ravel())

    return (estimates / weights[:, None]).reshape(image.shape)


def denoise_image_patches(image, sigma):
    """Two patch-group passes with residual back projection (Guo et al., Sec. III-D)."""
    first = _denoise_patch_groups(image, sigma)
    residual = image - first
    remaining_sigma = 0.65 * np.sqrt(max(0.0, sigma**2 - np.mean(residual**2)))
    projected = first + 0.5 * residual
    return np.clip(_denoise_patch_groups(projected, remaining_sigma), 0, 255)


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
