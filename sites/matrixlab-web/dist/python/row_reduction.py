"""Gauss–Jordan reduction with partial pivoting and optional teaching steps."""
import time

import numpy as np

RREF = "RREF"
SOLVE_RREF = "Giải hệ bằng RREF"
ROW_OPERATIONS = (RREF, SOLVE_RREF)


def reduce_rows(op, matrix, other):
    started = time.perf_counter()
    rows, columns = matrix.shape
    rhs_columns = other.shape[1] if other is not None else 0
    if op == SOLVE_RREF and (other is None or other.shape[0] != rows):
        raise ValueError("B phải có cùng số hàng với A.")
    if matrix.sparse or (other is not None and other.sparse):
        raise ValueError("RREF nhận đầu vào đặc. Hãy dùng Bảng ô hoặc văn bản dạng đặc.")
    if max(rows, columns + rhs_columns) > 128:
        raise ValueError("RREF nhận tối đa 128 hàng và 128 cột tính cả A và B.")

    a = matrix.dense()
    b = other.dense() if other is not None else np.empty((rows, 0))
    work = np.column_stack((a, b))
    trace = max(work.shape) <= 12
    steps = []

    def capture(label):
        if trace:
            steps.append((label, work.copy()))

    # Use the coefficient block alone to pick pivot rows. Component scales
    # avoid overflow when comparing magnitudes of complex input values.
    coefficient_scale = max(np.max(abs(a.real)), np.max(abs(a.imag)))
    relative_tol = np.finfo(float).eps * max(rows, columns)
    pivot_tol = relative_tol * coefficient_scale
    rhs_error_scale = np.maximum(np.max(abs(b.real), axis=0), np.max(abs(b.imag), axis=0))
    row_error = np.full(rows, relative_tol)
    pivots = []
    capture("Ma trận ban đầu")

    for column in range(columns):
        row = len(pivots)
        if row == rows:
            break
        pivot_row = row + int(np.argmax(abs(work[row:, column])))
        pivot = work[pivot_row, column]
        if abs(pivot) <= pivot_tol:
            work[row:, column] = 0
            continue
        if pivot_row != row:
            work[[row, pivot_row]] = work[[pivot_row, row]]
            row_error[[row, pivot_row]] = row_error[[pivot_row, row]]
            capture(f"Đổi hàng {row + 1} và {pivot_row + 1} để chọn pivot ở cột {column + 1}")
        if rhs_columns:
            row_error[row] /= abs(pivot)
        work[row] /= pivot
        work[row, column] = 1
        capture(f"Chuẩn hóa pivot ở hàng {row + 1}, cột {column + 1}")
        factors = work[:, column].copy()
        factors[row] = 0
        if np.any(factors):
            work -= factors[:, None] * work[row]
            work[:, column] = 0
            work[row, column] = 1
            if rhs_columns:
                row_error += abs(factors) * row_error[row]
            capture(f"Khử các phần tử còn lại ở cột {column + 1}")
        pivots.append(column)

    capture("Kết quả khử theo các cột của A")
    parts = {"[A | B] sau biến đổi" if rhs_columns else "RREF của A": work}
    rank = len(pivots)
    details = [f"Hạng A = {rank}.", "Cột pivot: " + (", ".join(str(p + 1) for p in pivots) or "không có") + "."]
    if rhs_columns:
        bounds = row_error[rank:, None] * rhs_error_scale
        inconsistent = np.any(abs(work[rank:, columns:]) > bounds, axis=0)
        particular = np.zeros((columns, rhs_columns), dtype=work.dtype)
        particular[pivots, :] = work[:rank, columns:]
        free = [column for column in range(columns) if column not in pivots]
        if not np.all(inconsistent) and free:
            basis = np.eye(columns, dtype=work.dtype)[:, free]
            basis[pivots, :] = -work[:rank, free]
            parts["Cơ sở không gian nghiệm thuần nhất"] = basis
        if not np.any(inconsistent):
            parts["Nghiệm riêng X₀" if free else "Nghiệm X"] = particular
        for index, invalid in enumerate(inconsistent):
            classification = "vô nghiệm" if invalid else ("vô số nghiệm" if free else "nghiệm duy nhất")
            details.append(f"Cột {index + 1} của B: {classification}.")
            if not invalid and np.any(inconsistent):
                parts[f"Nghiệm {'riêng ' if free else ''}cột {index + 1}"] = particular[:, index]
        if free and not np.all(inconsistent):
            details.append("Nghiệm tổng quát bằng nghiệm riêng cộng tổ hợp tuyến tính các cột của cơ sở thuần nhất.")
    if not trace:
        details.append("Xem từng bước với ma trận có tối đa 12 hàng và 12 cột tính cả A và B.")
    return parts, "\n".join(details), steps, (time.perf_counter() - started) * 1000, pivots
