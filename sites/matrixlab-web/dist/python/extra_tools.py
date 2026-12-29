"""Educational tools built from MatrixLab's own numerical routines."""
import time

import numpy as np

from algorithms import cholesky_lower
from computations import stable_norm
from custom_solver import compare_custom
from direct_solvers import LUSolver, QRSolver
from iterative_solvers import ConjugateGradientSolver, SteepestDescentSolver
from jacobi import jacobi_svd, numerical_rank
from matrix_files import number
from row_reduction import RREF, reduce_rows
from solver_contract import LinearProblem, SolverComparison

ROW_EDIT = "Biến đổi sơ cấp"
PROPERTIES = "Tính chất ma trận"
SPACES = "Không gian vector"
COMPARE = "So sánh LU / QR / CG / SD"
TRANSFORM = "Biến đổi 2D"
CUSTOM = "Thuật toán của bạn"
TOOLS = (ROW_EDIT, PROPERTIES, SPACES, COMPARE, TRANSFORM, CUSTOM)


def norm_ratio(values, scale):
    return stable_norm(values) / (scale or 1.0)


def edit_rows(a, options):
    action = options.get("rowAction")
    target = options.get("targetRow")
    source = options.get("sourceRow")
    if type(target) is not int or not 1 <= target <= len(a):
        raise ValueError("Hàng đích nằm ngoài ma trận A.")
    if action in ("swap", "add"):
        if type(source) is not int or not 1 <= source <= len(a) or source == target:
            raise ValueError("Hàng nguồn phải khác hàng đích và nằm trong A.")
    before = a
    if action == "swap":
        a = a.copy()
        a[[target - 1, source - 1]] = a[[source - 1, target - 1]]
        label = f"Đổi hàng {target} và {source}"
    elif action in ("scale", "add"):
        raw = options.get("factor")
        if not isinstance(raw, str):
            raise ValueError("Hãy nhập hệ số.")
        factor = number(raw.strip())
        a = a.astype(np.result_type(a, factor), copy=True)
        if action == "scale":
            if factor == 0:
                raise ValueError("Hệ số nhân hàng phải khác 0.")
            a[target - 1] *= factor
            label = f"Nhân hàng {target} với {raw}"
        else:
            a[target - 1] += factor * a[source - 1]
            label = f"Cộng ({raw}) lần hàng {source} vào hàng {target}"
    else:
        raise ValueError("Hãy chọn phép biến đổi hàng.")
    frames = [("Ma trận ban đầu", before), (label, a)] if max(a.shape) <= 12 else []
    return {"A sau biến đổi": a}, {}, label, frames


def is_hermitian(a, tolerance):
    return a.shape[0] == a.shape[1] and np.max(abs(a - a.conj().T)) <= tolerance


def properties(a):
    scale = np.max(abs(a))
    tolerance = 1e-12 * scale
    square = a.shape[0] == a.shape[1]
    hermitian = is_hermitian(a, tolerance)
    symmetric = square and np.max(abs(a - a.T)) <= tolerance
    positive = False
    if hermitian:
        try:
            cholesky_lower(a)
            positive = True
        except ValueError:
            pass
    _, singular, _ = jacobi_svd(a)
    rank = numerical_rank(singular, a.shape)
    condition = f"{singular[0] / singular[-1]:.6g}" if rank == min(a.shape) else "∞ (thiếu hạng số)"
    yes = lambda value: "Có" if value else "Không"
    details = "\n".join([
        f"Kích thước: {a.shape[0]} × {a.shape[1]}",
        f"Đối xứng: {yes(symmetric)}",
        f"Hermitian: {yes(hermitian)}",
        f"Tam giác trên: {yes(square and np.max(abs(np.tril(a, -1))) <= tolerance)}",
        f"Tam giác dưới: {yes(square and np.max(abs(np.triu(a, 1))) <= tolerance)}",
        f"Xác định dương Hermitian: {yes(positive)}",
        f"Hạng số: {rank}",
        f"Số điều kiện κ₂: {condition}",
        "Hạng và số điều kiện được ước lượng từ SVD Jacobi. Các kiểm tra cấu trúc dùng dung sai tương đối 10⁻¹²."
    ])
    return {"Giá trị kỳ dị": singular}, {"Hạng số": rank}, details, []


def vector_spaces(matrix, a):
    reduced, _, _, _, pivots = reduce_rows(RREF, matrix, None)
    rref = reduced["RREF của A"]
    rank = len(pivots)
    free = [index for index in range(a.shape[1]) if index not in pivots]
    parts = {}
    if rank:
        parts["Cơ sở không gian cột"] = a[:, pivots]
        parts["Cơ sở không gian hàng"] = rref[:rank, :]
    metrics = {}
    if free:
        basis = np.eye(a.shape[1], dtype=rref.dtype)[:, free]
        basis[pivots, :] = -rref[:rank, free]
        parts["Cơ sở không gian nghiệm"] = basis
        metrics["‖A · N‖F / ‖A‖F"] = norm_ratio(a @ basis, stable_norm(a))
    details = (
        f"Không gian cột: số chiều {rank}, mỗi cột là một vector cơ sở.\n"
        f"Không gian hàng: số chiều {rank}, mỗi hàng là một vector cơ sở.\n"
        f"Không gian nghiệm Ax = 0: số chiều {len(free)}, mỗi cột là một vector cơ sở.\n"
        "Không gian số chiều 0 có cơ sở rỗng."
    )
    return parts, metrics, details, []


# The only place that names concrete solvers from both subsystems.
BUILT_IN = (LUSolver(), QRSolver(), ConjugateGradientSolver(), SteepestDescentSolver())
COMPARISON = SolverComparison(BUILT_IN)


def compare(a, b, comparison=COMPARISON):
    return *comparison.run(LinearProblem(a, b)), []


def calculate_tool(op, matrix, other, options):
    started = time.perf_counter()
    if matrix.sparse or (other is not None and other.sparse):
        raise ValueError("Công cụ này nhận ma trận đặc.")
    if max(matrix.shape) > 128 or (other is not None and max(other.shape) > 128):
        raise ValueError("Công cụ này nhận tối đa 128 hàng và 128 cột.")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        a = matrix.dense()
        if op == ROW_EDIT:
            result = edit_rows(a, options)
        elif op == PROPERTIES:
            result = properties(a)
        elif op == SPACES:
            result = vector_spaces(matrix, a)
        elif op == COMPARE:
            result = compare(a, other.dense() if other is not None else None)
        elif op == CUSTOM:
            result = compare_custom(a, other.dense() if other is not None else None, options.get("source"), BUILT_IN)
        else:
            if a.shape != (2, 2) or other is None or other.shape != (2, 1):
                raise ValueError("Biến đổi 2D cần A kích thước 2 × 2 và vector B kích thước 2 × 1.")
            b = other.dense()
            if np.iscomplexobj(a) or np.iscomplexobj(b):
                raise ValueError("Đồ thị 2D chỉ nhận số thực.")
            result = ({"Vector ban đầu": b, "Vector sau biến đổi": a @ b}, {},
                      "Nhân A với vector B để tìm tọa độ sau biến đổi.", [])
    return *result, (time.perf_counter() - started) * 1000
