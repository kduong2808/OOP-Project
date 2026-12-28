"""Browser-local sparse linear algebra. Input A stays sparse on this path."""
from dataclasses import dataclass
import math
import time

import numpy as np
from sparse_algorithms import sparse_lu, solve_sparse_lu, row_maps, from_rows
from scipy import sparse, __version__ as scipy_version
from scipy.sparse.csgraph import reverse_cuthill_mckee, structural_rank
from scipy.sparse import linalg as sla

from computations import DENSE_BACKENDS, calculate, ratio, stable_norm, validate_inputs
from errors import BudgetExceededError, NotConvergedError, NotPositiveDefiniteError, OutOfRangeError, SingularSystemError


MAX_DIM = 50_000
MAX_NNZ = 400_000
MAX_OUTPUT = 400_000
MAX_BASIS = 2_000_000
ITER_TOL = 1e-10
MAX_ITER = 3_000
PROBES = 3


@dataclass(frozen=True)
class SparseResult:
    parts: dict
    metrics: dict
    details: str
    ms: float
    backend: str


def _csr(matrix):
    if not matrix.sparse:
        values = np.asarray(matrix.values)
        return sparse.csr_matrix(values, dtype=np.complex128 if np.iscomplexobj(values) else np.float64)
    count = len(matrix.values)
    rows = np.fromiter((i for i, _, _ in matrix.values), dtype=np.int32, count=count)
    cols = np.fromiter((j for _, j, _ in matrix.values), dtype=np.int32, count=count)
    dtype = np.complex128 if any(isinstance(v, complex) for _, _, v in matrix.values) else np.float64
    data = np.fromiter((v for _, _, v in matrix.values), dtype=dtype, count=count)
    return sparse.csr_matrix((data, (rows, cols)), shape=matrix.shape)


def _check_budget(amount, message):
    if amount > MAX_OUTPUT:
        raise BudgetExceededError(message + " Giới hạn mỗi kết quả là 400.000 giá trị.", limit=MAX_OUTPUT)


def _positive_k_budget(length, ncv, output):
    _check_budget(output, "Các vector kết quả quá lớn. Hãy giảm k.")
    if length * ncv > MAX_BASIS:
        raise ValueError("Không gian lặp quá lớn. Hãy giảm k hoặc chọn ma trận nhỏ hơn.")


def _peak(a):
    return max(float(np.max(np.abs(a.data.real), initial=0)),
               float(np.max(np.abs(a.data.imag), initial=0)))


def _scaled_copy(a, peak):
    scaled = a.copy()
    scaled.data.real[:] /= peak
    if np.iscomplexobj(scaled.data):
        scaled.data.imag[:] /= peak
    return scaled


def _product(a, b):
    counts_a = np.bincount(a.indices, minlength=a.shape[1])
    counts_b = np.diff(b.indptr).astype(np.int64)
    operations = int(counts_a @ counts_b)
    if operations > 10_000_000:
        raise ValueError("Tích ma trận có quá nhiều phép nhân tiềm năng. Hãy giảm kích thước.")
    _check_budget(min(a.shape[0] * b.shape[1], operations),
                  "Cận trên số phần tử của tích quá lớn.")
    return a @ b


def _probe_vectors(columns):
    return np.random.default_rng(52).choice([-1.0, 1.0], size=(columns, PROBES))


def _probe_residual(difference, a):
    """Estimate ‖E‖F/‖A‖F from E·Z.

    Entries of Z are independent ±1, so the mean of ‖EZ‖F² is PROBES·‖E‖F².
    Dividing by ‖Z‖F = sqrt(PROBES·n) instead would understate the residual by sqrt(n).
    """
    return ratio(stable_norm(difference), stable_norm(a.data) * math.sqrt(PROBES))


def _factor_probes(a, left, right):
    """Estimate the relative factor residual without forming left @ right."""
    vectors = _probe_vectors(a.shape[1])
    return _probe_residual(a @ vectors - left @ (right @ vectors), a)


def _lu(a):
    p, left, right = sparse_lu(a)
    residual = _factor_probes(a[p, :], left, right)
    parts = {"p (chỉ số từ 1)": p + 1, "L": left, "U": right}
    if a.shape[0] == a.shape[1] and np.all(right.diagonal()):
        # Preserve the web square-system export schema. Row pivoting leaves q unchanged.
        parts = {"p (hàng, từ 1)": p + 1, "q (cột, từ 1)": np.arange(1, a.shape[1]+1),
                 "L": left, "U": right}
    return (parts, {"Phần dư qua 3 vector thử": residual},
            "Khử Gauss thưa có chọn pivot hàng. Các vector hoán vị dùng chỉ số từ 1.",
            "LU pivot hàng (MatrixLab)")


def _cholesky(a):
    if (a != a.conj().T).nnz:
        raise ValueError("Cholesky thưa yêu cầu A Hermitian.")
    order = reverse_cuthill_mckee(a, symmetric_mode=True)
    ordered = a[order, :][:, order]
    factor = sla.splu(ordered.tocsc(), permc_spec="NATURAL", diag_pivot_thresh=0,
                      options={"SymmetricMode": True, "Equil": False})
    if np.any(factor.perm_r != np.arange(a.shape[0])):
        raise NotPositiveDefiniteError("Cholesky thưa yêu cầu A xác định dương.")
    diagonal = factor.U.diagonal()
    if np.any(diagonal.real <= 0) or np.any(
        np.abs(diagonal.imag) > 1e-12 * np.abs(diagonal.real)
    ):
        raise NotPositiveDefiniteError("Cholesky thưa yêu cầu A xác định dương.")
    left = factor.L.multiply(np.sqrt(diagonal.real)[None, :]).tocsc()
    _check_budget(left.nnz, "Phân rã Cholesky tạo quá nhiều phần tử khác 0.")
    right = left.conj().T
    residual = _factor_probes(ordered, left, right)
    return ({"p (chỉ số từ 1)": order + 1, "L": left, "Lᴴ": right},
            {"Phần dư qua 3 vector thử": residual},
            "Sắp xếp đối xứng bằng Reverse Cuthill–McKee. Tách LDLᴴ từ SuperLU không đổi pivot "
            "và hấp thụ √D vào L. A[p, :][:, p] = L·Lᴴ.",
            "SuperLU LDLᴴ")


def _solve(a, b, least_squares):
    width = b.shape[1]
    _check_budget(max(a.shape) * width, "Hệ có quá nhiều giá trị vế phải hoặc nghiệm.")
    dtype = np.result_type(a.dtype, b.dtype)
    a = a.astype(dtype, copy=False)
    b = b.tocsc()
    scale = stable_norm(a.data)
    if least_squares:
        x = np.empty((a.shape[1], width), dtype=dtype)
        adjoint = a.conj().T.tocsr()
    else:
        rhs_matrix = b.toarray().astype(dtype, copy=False)
        x = solve_sparse_lu(a, rhs_matrix)
    worst_residual = worst_optimality = 0.0
    for col in range(width):
        if least_squares:
            rhs = b[:, col].toarray().ravel().astype(dtype, copy=False)
            solution, stop, *_ = sla.lsmr(a, rhs, atol=ITER_TOL, btol=ITER_TOL, maxiter=MAX_ITER)
            if stop in (3, 6, 7):
                raise NotConvergedError("LSMR chưa hội tụ tin cậy. Hãy kiểm tra điều kiện hoặc chuẩn hóa hệ.")
            x[:, col] = solution
        else:
            rhs = rhs_matrix[:, col]
        residual = a @ x[:, col] - rhs
        denominator = scale * stable_norm(x[:, col]) + stable_norm(rhs)
        worst_residual = max(worst_residual, ratio(stable_norm(residual), denominator))
        if least_squares:
            optimality = ratio(stable_norm(adjoint @ residual), scale * denominator)
            worst_optimality = max(worst_optimality, optimality)
    metrics = {"Phần dư chuẩn hóa lớn nhất": worst_residual}
    if least_squares:
        metrics["Điều kiện tối ưu lớn nhất"] = worst_optimality
    algorithm = "LSMR" if least_squares else "LU pivot hàng (MatrixLab)"
    return {"Nghiệm X": x}, metrics, f"{algorithm} giữ ma trận hệ số ở dạng thưa.", algorithm


def _svd(a, k):
    m, n = a.shape
    size = min(m, n)
    ncv = min(size, max(2 * k + 1, 20))
    _positive_k_budget(size, ncv, (m + n) * k)
    peak = _peak(a)
    if peak == 0.0:
        u = sparse.eye(m, k, format="csr", dtype=a.dtype)
        vh = sparse.eye(k, n, format="csr", dtype=a.dtype)
        return ({"U": u, "Giá trị kỳ dị": np.zeros(k), "Vᴴ": vh},
                {"Sai số xấp xỉ": 0.0, "Phần dư bộ ba": 0.0},
                "Ma trận 0 có mọi giá trị kỳ dị bằng 0.", "SVD ma trận 0")
    scaled = _scaled_copy(a, peak)
    if size == 1:
        s = np.array([stable_norm(scaled.data)])
        if m == 1:
            u, vh = np.ones((1, 1)), (scaled / s[0]).toarray()
        else:
            u, vh = (scaled / s[0]).toarray(), np.ones((1, 1))
        algorithm = "SVD vector"
    else:
        u, s, vh = sla.svds(scaled, k=k, ncv=ncv if ncv < size else None, tol=ITER_TOL,
                            maxiter=MAX_ITER, which="LM", rng=52)
        order = np.argsort(-s)
        u, s, vh = u[:, order], s[order], vh[order, :]
        algorithm = "SVD/ARPACK"
    scale = stable_norm(scaled.data)
    v = vh.conj().T
    residual = max(ratio(stable_norm(scaled @ v - u * s), scale),
                   ratio(stable_norm(scaled.conj().T @ u - v * s), scale))
    if residual > 1e-7:
        raise ValueError("SVD thưa chưa đạt ngưỡng kiểm chứng của các bộ ba kỳ dị.")
    energy = min(1.0, ratio(stable_norm(s), scale))
    return ({"U": u, "Giá trị kỳ dị": s * peak, "Vᴴ": vh},
            {"Sai số xấp xỉ (ước tính từ năng lượng phổ)": math.sqrt(max(0.0, (1-energy)*(1+energy))),
             "Phần dư bộ ba": residual,
             "Trực chuẩn U": stable_norm(u.conj().T @ u - np.eye(k)),
             "Trực chuẩn V": stable_norm(vh @ v - np.eye(k))},
            f"{algorithm} tính trực tiếp {k} bộ ba kỳ dị lớn nhất. "
            "Sai số xấp xỉ được ước tính từ chuẩn Frobenius, không tạo ma trận tái dựng đặc.",
            algorithm)


def _eigen(a, k, symmetric):
    n = a.shape[0]
    ncv = min(n, max(2 * k + 1, 20))
    _positive_k_budget(n, ncv, n * k)
    peak = _peak(a)
    if peak == 0.0:
        return ({"Trị riêng": np.zeros(k), "Vector riêng": sparse.eye(n, k, format="csr")},
                {"Phần dư lớn nhất": 0.0}, "Ma trận 0 có mọi trị riêng bằng 0.", "Phổ ma trận 0")
    scaled = _scaled_copy(a, peak)
    solver = sla.eigsh if symmetric else sla.eigs
    eigenvalues, vectors = solver(scaled, k=k, which="LM", ncv=ncv, tol=ITER_TOL,
                                  maxiter=MAX_ITER, rng=52)
    order = np.argsort(-np.abs(eigenvalues), kind="stable")
    eigenvalues, vectors = eigenvalues[order], vectors[:, order]
    errors = scaled @ vectors - vectors * eigenvalues
    scale = stable_norm(scaled.data)
    residual = max(ratio(stable_norm(err), (scale + abs(value)) * stable_norm(vector))
                   for err, value, vector in zip(errors.T, eigenvalues, vectors.T))
    if residual > 1e-7:
        raise ValueError("Trị riêng thưa chưa đạt ngưỡng kiểm chứng phần dư.")
    algorithm = "eigsh/ARPACK" if symmetric else "eigs/ARPACK"
    return ({"Trị riêng": eigenvalues * peak, "Vector riêng": vectors},
            {"Phần dư lớn nhất": residual},
            f"{algorithm} chỉ tính {k} trị riêng có môđun lớn nhất.",
            algorithm)


def _rotate_rows(first, second, cosine, sine):
    """Apply [[c,s],[-conj(s),c]] to sparse row dictionaries."""
    new_first, new_second = {}, {}
    conjugate = np.conj(sine)
    for col in first.keys() | second.keys():
        x, y = first.get(col, 0), second.get(col, 0)
        top, bottom = cosine * x + sine * y, -conjugate * x + cosine * y
        if top:
            new_first[col] = top
        if bottom:
            new_second[col] = bottom
    return new_first, new_second


def _qr(a):
    m, n = a.shape
    rank_limit = min(m, n)
    rows, columns = row_maps(a)
    rotations = []
    size, updates = a.nnz, 0
    for col in range(rank_limit):
        for row in sorted(columns[col]):
            if row <= col:
                continue
            x, y = rows[col].get(col, 0), rows[row][col]
            updates += len(rows[col]) + len(rows[row])
            if updates > 1_000_000 or len(rotations) >= MAX_OUTPUT // 4:
                raise BudgetExceededError("QR thưa tạo quá nhiều phép xoay hoặc fill-in cho trình duyệt.")
            ax, ay = abs(x), abs(y)
            r = math.hypot(ax, ay)
            phase = x / ax if ax else 1.0
            cosine = ax / r
            sine = phase * (np.conj(y) / r)
            old_top, old_bottom = rows[col], rows[row]
            top, bottom = _rotate_rows(old_top, old_bottom, cosine, sine)
            top[col] = phase * r
            bottom.pop(col, None)
            size += len(top) + len(bottom) - len(old_top) - len(old_bottom)
            _check_budget(size, "QR thưa tạo quá nhiều phần tử khác 0.")
            for index, old, new in ((col, old_top, top), (row, old_bottom, bottom)):
                for key in old.keys() - new.keys():
                    columns[key].remove(index)
                for key in new.keys() - old.keys():
                    columns[key].add(index)
            rows[col], rows[row] = top, bottom
            rotations.append((col, row, cosine, sine))
    upper = from_rows(rows[:rank_limit], (rank_limit, n), a.dtype)
    vectors = _probe_vectors(n)
    reconstructed = np.zeros((m, PROBES), dtype=a.dtype)
    reconstructed[:rank_limit] = upper @ vectors
    for i, j, c, s in reversed(rotations):
        x, y = reconstructed[i].copy(), reconstructed[j].copy()
        reconstructed[i], reconstructed[j] = c * x - s * y, np.conj(s) * x + c * y
    residual = _probe_residual(a @ vectors - reconstructed, a)
    q = _materialize_q(m, rank_limit, rotations, a.dtype)
    if q is not None:
        parts = {"Q": q, "R": upper}
        details = "Q và R được lưu ở dạng COO. A = Q·R với Q rút gọn."
    else:
        values = [(i + 1, j + 1, c, s) for i, j, c, s in rotations]
        parts = {"R": upper, "Xoay Q (i, j, c, s)": np.asarray(values, dtype=a.dtype),
                 "Kích thước Q": np.array([m, rank_limit])}
        details = ("Q được biểu diễn ngầm bằng các dòng i, j, c, s theo thứ tự khử, chỉ số từ 1. "
                   "Để nhân Q: bổ sung hàng 0 tới m hàng, rồi áp dụng Gᴴ theo thứ tự ngược. "
                   "G = [[c,s],[-liên hợp(s),c]].")
    return (parts, {"Phần dư qua 3 vector thử": residual},
            "QR dùng phép xoay Givens trên các hàng thưa. " + details, "QR Givens")


def _materialize_q(m, r, rotations, dtype):
    rows = [{i: 1.0} if i < r else {} for i in range(m)]
    size, updates = r, 0
    for i, j, c, s in reversed(rotations):
        original = len(rows[i]) + len(rows[j])
        updates += original
        if updates > 1_000_000:
            return None
        rows[i], rows[j] = _rotate_rows(rows[i], rows[j], c, -s)
        size += len(rows[i]) + len(rows[j]) - original
        if size > MAX_OUTPUT:
            return None
    return from_rows(rows, (m, r), dtype)


def _dense_limit(matrix, other):
    return all(data is None or (
        max(data.shape) <= 900 and math.prod(data.shape) <= 400_000
    ) for data in (matrix, other))


def _dense_fallback(op, matrix, other, k, reason):
    if not _dense_limit(matrix, other):
        raise ValueError(reason + " Chế độ đặc nhận tối đa 900 hàng/cột và 400.000 ô.")
    parts, metrics, details, elapsed = calculate(op, matrix, other, k)
    return SparseResult(parts, metrics, f"{reason} Lần chạy này dùng chế độ đặc.\n{details}",
                        elapsed, f"{DENSE_BACKENDS[op]} · dạng đặc")


def calculate_sparse(op, matrix, other=None, k=0):
    """Select a sparse algorithm and preserve the existing result interchange format."""
    validate_inputs(op, matrix, other, k, dense=False)
    for item in (matrix, other):
        if item is not None and (max(item.shape) > MAX_DIM or item.nnz > MAX_NNZ):
            raise ValueError("Chế độ thưa nhận tối đa 50.000 hàng/cột và 400.000 phần tử khác 0.")
    if op in ("Nghịch đảo", "Giả nghịch đảo"):
        return _dense_fallback(op, matrix, other, k, "Nghịch đảo đầy đủ có thể là ma trận đặc. "
                               "Để tìm nghiệm, hãy chọn Giải AX = B hoặc Bình phương tối thiểu.")
    if op in ("SVD", "Trị riêng") and k == 0:
        return _dense_fallback(op, matrix, other, k, "k = 0 yêu cầu toàn phổ. "
                               "Với ma trận lớn, hãy chọn k nhỏ hơn để tính từng phần.")

    start = time.perf_counter()
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            a = _csr(matrix)
            if op == "LU":
                result = _lu(a)
            elif op == "Cholesky":
                result = _cholesky(a)
            elif op == "QR":
                result = _qr(a)
            elif op == "SVD":
                size = min(a.shape)
                if size > 1 and k >= size - int(np.iscomplexobj(a.data)):
                    return _dense_fallback(op, matrix, other, k, "k quá gần số thành phần tối đa "
                                           "đối với SVD lặp. Hãy giảm k cho ma trận lớn.")
                result = _svd(a, k)
            elif op == "Trị riêng":
                symmetric = not np.iscomplexobj(a.data) and (a != a.T).nnz == 0
                if k >= a.shape[0] - (0 if symmetric else 1):
                    return _dense_fallback(op, matrix, other, k, "k quá gần kích thước ma trận "
                                           "đối với bộ giải lặp. Hãy giảm k cho ma trận lớn.")
                result = _eigen(a, k, symmetric)
            elif op in ("Giải AX = B", "Bình phương tối thiểu"):
                result = _solve(a, _csr(other), op == "Bình phương tối thiểu")
            elif op == "Thống kê":
                result = ({"Chuẩn Frobenius": stable_norm(a.data),
                           "Hạng cấu trúc (cận trên)": structural_rank(a),
                           "nnz": a.nnz}, {},
                          "Hạng cấu trúc chỉ dựa vào vị trí phần tử khác 0 và là cận trên của hạng số.",
                          "CSR")
            else:
                if op == "Chuyển vị":
                    z = a.T
                elif op == "Liên hợp chuyển vị":
                    z = a.conj().T
                else:
                    b = _csr(other)
                    z = a + b if op == "A + B" else a - b if op == "A − B" else _product(a, b)
                result = {"Kết quả": z}, {}, "Phép toán giữ dữ liệu ở dạng thưa.", "CSR"

            parts, metrics, details, algorithm = result
            for value in parts.values():
                if sparse.issparse(value):
                    value.eliminate_zeros()
                    _check_budget(value.nnz, "Kết quả thưa có quá nhiều phần tử khác 0.")
                    value = value.data
                if not np.isfinite(value).all():
                    raise ValueError("Kết quả vượt miền số hữu hạn.")
            if not all(np.isfinite(value) for value in metrics.values()):
                raise ValueError("Chỉ số kiểm chứng vượt miền số hữu hạn.")
    except sla.ArpackNoConvergence as exc:
        raise NotConvergedError("Bộ giải lặp chưa hội tụ. Hãy giảm k hoặc chuẩn hóa ma trận.") from exc
    except (FloatingPointError, np.linalg.LinAlgError, sla.ArpackError) as exc:
        raise OutOfRangeError("Tính toán thưa gặp lỗi số. Hãy chuẩn hóa đầu vào hoặc giảm k.") from exc
    except RuntimeError as exc:
        raise SingularSystemError("Không phân rã được ma trận thưa. Hãy kiểm tra tính suy biến và điều kiện của ma trận.") from exc
    return SparseResult(parts, metrics, details, (time.perf_counter() - start) * 1000,
                        f"SciPy {scipy_version} · {algorithm}")
