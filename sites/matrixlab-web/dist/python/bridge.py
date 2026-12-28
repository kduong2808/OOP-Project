"""A JSON-only boundary shared by the browser worker and local integration tests."""
import base64
import json
from pathlib import Path
import tempfile
import time
from itertools import islice

import numpy as np

from computations import DENSE_BACKENDS, calculate
from errors import InvalidFileError, OutOfRangeError, error_record
from jacobi import denoise_image_patches, jacobi_svd, numerical_rank
from matrix_files import Matrix, read_matrix_file, write_matrix_file
from project_store import import_desktop_project, matrix_record, validate_project
from row_reduction import ROW_OPERATIONS, SOLVE_RREF, reduce_rows
from extra_tools import TOOLS, calculate_tool

OPERATIONS = ("LU", "QR", "SVD", "Trị riêng", "Giải AX = B", "Bình phương tối thiểu",
              "A + B", "A − B", "A × B", "Chuyển vị", "Liên hợp chuyển vị", "Thống kê",
              "Nghịch đảo", "Giả nghịch đảo", "Cholesky", *ROW_OPERATIONS, *TOOLS)


def describe(matrix):
    return {**matrix.record(), "shape": list(matrix.shape), "nnz": matrix.nnz,
            "positions": [[i, j] for i, j, _ in islice(matrix.nonzeros(), 15000)]}


def parse_operand(record, label):
    try:
        return matrix_record(record)
    except ValueError as error:
        raise ValueError(f"{label}: {error}") from error


def encode_parts(parts, digits):
    components, previews = {}, {}
    for name, value in parts.items():
        if hasattr(value, "tocoo"):
            coordinates = value.tocoo()
            order = np.lexsort((coordinates.col, coordinates.row))
            entries = tuple(zip(coordinates.row[order].tolist(), coordinates.col[order].tolist(),
                                coordinates.data[order].tolist()))
            matrix = Matrix(name, coordinates.shape, entries, sparse=True)
            header = f"{matrix.shape[0]} × {matrix.shape[1]} · COO · nnz = {matrix.nnz}"
            sample = [f"{i + 1} {j + 1}  {v:.{digits}g}" for i, j, v in entries[:32]]
            if matrix.nnz > len(sample):
                sample.append(f"… xem {len(sample)} / {matrix.nnz} phần tử")
            previews[name] = "\n".join([header, "hàng cột  giá trị", *sample])
        else:
            matrix = Matrix.from_array(name, value)
            previews[name] = np.array2string(np.asarray(value), precision=digits, threshold=220, max_line_width=80)
        components[name] = matrix.record()
    return components, previews


def dispatch(request):
    req = json.loads(request)
    action, payload = req["action"], req["payload"]
    if action == "calculate":
        a = parse_operand(payload["a"], "A")
        b = parse_operand(payload["b"], "B") if payload.get("b") else None
        digits = payload.get("digits", 7)
        if type(digits) is not int or not 2 <= digits <= 12:
            raise ValueError("Chữ số hiển thị phải từ 2 đến 12.")
        k = payload.get("k", 0)
        op = payload["op"]
        steps = []

        def capture(label, values):
            steps.append({"label": label, "matrix": Matrix.from_array("Bước giải", values).record()})

        if op in TOOLS:
            options = payload.get("options", {})
            if not isinstance(options, dict):
                raise ValueError("Tham số công cụ không hợp lệ.")
            try:
                parts, metrics, details, frames, ms = calculate_tool(op, a, b, options)
                for label, values in frames:
                    capture(label, values)
            except FloatingPointError as exc:
                raise OutOfRangeError("Phép tính vượt miền số; hãy chuẩn hóa dữ liệu đầu vào.") from exc
            backend = "MatrixLab"
        elif op in ROW_OPERATIONS:
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    parts, details, frames, ms, _ = reduce_rows(op, a, b if op == SOLVE_RREF else None)
                    for label, values in frames:
                        capture(label, values)
            except FloatingPointError as exc:
                raise OutOfRangeError("Phép tính vượt miền số; hãy chuẩn hóa dữ liệu đầu vào.") from exc
            metrics = {}
            backend = "Gauss–Jordan (MatrixLab)"
        elif a.sparse or (b and b.sparse):
            from sparse_engine import calculate_sparse

            result = calculate_sparse(payload["op"], a, b, k)
            parts, metrics, details, ms, backend = (
                result.parts, result.metrics, result.details, result.ms, result.backend
            )
        else:
            trace_supported = op in ("LU", "QR", "Cholesky", "Giải AX = B")
            trace_available = max(a.shape) <= 12 and (b is None or max(b.shape) <= 12)
            parts, metrics, details, ms = calculate(
                op, a, b, k, capture=capture if trace_supported and trace_available else None)
            if trace_supported and not trace_available:
                details += "\nXem từng bước với đầu vào tối đa 12 hàng và 12 cột mỗi ma trận."
            backend = DENSE_BACKENDS.get(payload["op"], f"NumPy {np.__version__}")
            if k and payload["op"] in ("Trị riêng", "SVD"):
                details = "Với đầu vào đặc, bộ giải tính toàn phổ rồi mới chọn k thành phần.\n" + details
        components, previews = encode_parts(parts, digits)
        return json.dumps(dict(components=components, previews=previews, metrics=metrics,
                               details=details.strip(), ms=ms, backend=f"{backend} · WebAssembly",
                               matrix=describe(a), steps=steps), ensure_ascii=False, allow_nan=False)
    if action == "svd_image":
        if not isinstance(payload, dict):
            raise ValueError("Dữ liệu ảnh không hợp lệ.")
        rows, cols, data = payload.get("rows"), payload.get("cols"), payload.get("data")
        if type(rows) is not int or type(cols) is not int or not (1 <= rows <= 512 and 1 <= cols <= 512):
            raise ValueError("Kích thước ảnh phải từ 1 × 1 đến 512 × 512.")
        if rows * cols > 400_000:
            raise ValueError("Ảnh vượt quá giới hạn 400.000 pixel.")
        channels = payload.get("channels", 1)
        if type(channels) is not int or channels not in (1, 3):
            raise ValueError("Ảnh phải có một kênh xám hoặc ba kênh RGB.")
        sigma = payload.get("gaussianSigma", 0)
        if type(sigma) not in (int, float) or not 0 <= sigma <= 80:
            raise ValueError("Độ lệch chuẩn Gaussian phải nằm trong khoảng 0 đến 80.")
        height, width = rows, cols
        # RGB samples are packed along the longer axis by the image editor.
        if cols >= rows:
            cols *= channels
        else:
            rows *= channels
        if not isinstance(data, list) or len(data) != rows * cols:
            raise ValueError("Số lượng pixel không khớp kích thước ảnh.")
        try:
            matrix = np.asarray(data, dtype=float).reshape((rows, cols))
        except (TypeError, ValueError) as exc:
            raise ValueError("Ma trận pixel phải là số thực hợp lệ.") from exc
        if not np.isfinite(matrix).all():
            raise ValueError("Ma trận ảnh chứa giá trị không hữu hạn.")
        try:
            start = time.perf_counter()
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                if sigma > 0:
                    if width >= height:
                        image = matrix.reshape(height, width, channels)
                    else:
                        image = matrix.reshape(height, channels, width).transpose(0, 2, 1)
                    filtered = denoise_image_patches(image, sigma)
                    if width < height:
                        filtered = filtered.transpose(0, 2, 1)
                    matrix = filtered.reshape(rows, cols)
                svd_start = time.perf_counter()
                u, s, vh = jacobi_svd(matrix)
                rank = numerical_rank(s, matrix.shape)
            ms = (time.perf_counter() - svd_start) * 1000.0
        except FloatingPointError as exc:
            raise ValueError("Phép tính SVD vượt miền số hữu hạn.") from exc
        if not (np.isfinite(u).all() and np.isfinite(s).all() and np.isfinite(vh).all()):
            raise ValueError("Kết quả SVD chứa giá trị không hữu hạn.")
        return json.dumps({
            "rows": rows,
            "cols": cols,
            "kMax": int(min(rows, cols)),
            "numericalRank": int(rank),
            "u": u.tolist(),
            "s": s.tolist(),
            "vh": vh.tolist(),
            "ms": float(ms),
            "denoiseMs": (svd_start - start) * 1000.0 if sigma > 0 else 0,
            "backend": "Jacobi một phía (MatrixLab) · WebAssembly",
        }, ensure_ascii=False, allow_nan=False)
    if action == "parse":
        return json.dumps(describe(matrix_record(payload)), ensure_ascii=False, allow_nan=False)
    if action == "project":
        try:
            if isinstance(payload, dict) and "schema_version" not in payload and "version" in payload:
                payload = import_desktop_project(payload, OPERATIONS)
            validate_project(payload, OPERATIONS)
        except ValueError as exc:
            raise InvalidFileError(str(exc)) from exc
        return json.dumps(payload, ensure_ascii=False, allow_nan=False)
    if action in ("import", "export"):
        with tempfile.TemporaryDirectory() as directory:
            if action == "import":
                name = Path(payload["filename"]).name
                path = Path(directory)/name
                path.write_bytes(base64.b64decode(payload["data"], validate=True))
                result = describe(read_matrix_file(path))
            else:
                suffix = payload["extension"]
                if suffix not in ("csv", "mtx", "npz"):
                    raise ValueError("Định dạng xuất không được hỗ trợ.")
                path = Path(directory)/f"matrix.{suffix}"
                write_matrix_file(matrix_record(payload["matrix"]), path)
                result = {"data": base64.b64encode(path.read_bytes()).decode("ascii")}
        return json.dumps(result, ensure_ascii=False, allow_nan=False)
    raise ValueError("Yêu cầu chưa được hỗ trợ.")


def respond(request):
    """Boundary used by the worker: success or the shared error record, never an exception."""
    try:
        return '{"ok": true, "result": ' + dispatch(request) + '}'
    except Exception as exc:
        return json.dumps({"ok": False, "error": error_record(exc)}, ensure_ascii=False, default=str)
