"""Validate a project completely before replacing the current session."""
import math

import numpy as np

from matrix_files import Matrix


def matrix_record(record):
    if not isinstance(record, dict):
        raise ValueError("Bản ghi ma trận không hợp lệ.")
    name = record.get("name")
    if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 64
            or name != name.strip() or not isinstance(record.get("source"), str)
            or not isinstance(record.get("sparse"), bool)):
        raise ValueError("Tên, dữ liệu hoặc kiểu ma trận không hợp lệ.")
    return Matrix.parse(name, record["source"], record["sparse"])


def _validate_draft(editor):
    if (not isinstance(editor, dict)
            or not all(isinstance(editor.get(key), str) for key in ("name", "source"))
            or type(editor.get("raw")) is not bool or type(editor.get("sparse")) is not bool):
        raise ValueError("Dữ liệu vùng soạn thảo không hợp lệ.")
    if editor["raw"]:
        return None
    # Preserve unfinished cell values verbatim so a draft can be corrected after opening.
    cells = editor.get("cells")
    if (not isinstance(cells, list) or not 1 <= len(cells) <= 16
            or not isinstance(cells[0], list) or not 1 <= len(cells[0]) <= 16
            or any(not isinstance(row, list) or len(row) != len(cells[0])
                   or any(not isinstance(value, str) for value in row) for row in cells)):
        raise ValueError("Dữ liệu lưới không hợp lệ.")
    return cells


def import_desktop_project(payload, operations):
    """Convert a v1 desktop session, including sessions exported by the CG/SD lab."""
    matrices = payload.get("matrices")
    operation = payload.get("operation")
    if operation == "Giải hệ AX = B":
        operation = "Giải AX = B"
    if (type(payload.get("version")) is not int or payload["version"] != 1
            or not isinstance(operation, str) or operation not in operations
            or not isinstance(matrices, dict) or set(matrices) != {"A", "B"}):
        raise ValueError("Phiên desktop phải có ma trận A, B và phép tính hợp lệ.")
    records = []
    for name in ("A", "B"):
        matrix = matrices[name]
        if not isinstance(matrix, dict) or type(matrix.get("sparse")) is not bool:
            raise ValueError(f"{name}: bản ghi desktop không hợp lệ.")
        real, imaginary = matrix.get("real"), matrix.get("imag")
        if matrix["sparse"]:
            shape, rows, columns = matrix.get("shape"), matrix.get("row"), matrix.get("col")
            if (not isinstance(shape, list) or len(shape) != 2
                    or any(type(n) is not int or not 1 <= n <= 50_000 for n in shape)
                    or not all(isinstance(v, list) for v in (rows, columns, real, imaginary))
                    or not len(rows) == len(columns) == len(real) == len(imaginary) <= 400_000
                    or any(type(i) is not int or not 0 <= i < shape[0] for i in rows)
                    or any(type(j) is not int or not 0 <= j < shape[1] for j in columns)
                    or any(type(v) not in (int, float) for v in (*real, *imaginary))):
                raise ValueError(f"{name}: tọa độ COO desktop không hợp lệ.")
            lines = [f"{shape[0]} {shape[1]}"]
            for i, j, x, y in zip(rows, columns, real, imaginary):
                lines.append(f"{i+1} {j+1} {complex(x, y) if y else x}")
            records.append(Matrix.parse(name, "\n".join(lines), True).record())
        else:
            try:
                real, imaginary = np.asarray(real), np.asarray(imaginary)
                if (real.ndim != 2 or real.shape != imaginary.shape
                        or real.dtype.kind not in "iuf" or imaginary.dtype.kind not in "iuf"
                        or real.size > 400_000):
                    raise ValueError("Phần thực và ảo phải là bảng số cùng kích thước.")
                values = real.astype(float)
                if np.any(imaginary):
                    values = values.astype(complex)
                    values.imag = imaginary
                records.append(Matrix.from_array(name, values).record())
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"{name}: dữ liệu đặc desktop không hợp lệ.") from exc
    a, b = ({**record, "raw": True} for record in records)
    return {"schema_version": 1, "matrices": records, "runs": [],
            "editor": {**a, "op": operation, "b": "B", "bDraft": b, "k": "0", "digits": 7}}


def validate_project(payload, operations):
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int or payload["schema_version"] != 1:
        raise ValueError("Phiên bản tệp chưa được hỗ trợ.")
    if not isinstance(payload.get("matrices"), list) or not isinstance(payload.get("runs"), list):
        raise ValueError("Danh mục ma trận hoặc lịch sử không hợp lệ.")
    matrices = [matrix_record(item) for item in payload["matrices"]]
    if len({m.name.casefold() for m in matrices}) != len(matrices):
        raise ValueError("Dự án có tên ma trận trùng nhau khi bỏ phân biệt hoa thường.")
    ids = set()
    for item in payload["runs"]:
        if not isinstance(item, dict) or not {"id", "op", "a", "b", "k", "backend", "result", "verify", "details", "ms", "status"} <= item.keys():
            raise ValueError("Phiên tính thiếu dữ liệu.")
        if (not all(isinstance(item[key], str) for key in ("id", "op", "backend", "result", "verify", "details", "status"))
                or not item["id"] or item["id"] in ids or item["op"] not in operations
                or item["status"] not in ("Hoàn tất", "Lỗi", "Đã hủy")
                or type(item["k"]) is not int or item["k"] < 0):
            raise ValueError("Thuộc tính phiên tính không hợp lệ.")
        ids.add(item["id"])
        if "digits" in item and (type(item["digits"]) is not int or not 2 <= item["digits"] <= 12):
            raise ValueError("Số chữ số hiển thị phải từ 2 đến 12.")
        matrix_record(item["a"])
        if item["b"] is not None:
            matrix_record(item["b"])
        ms = item["ms"]
        if ms is not None and (type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0):
            raise ValueError("Thời gian tính phải hữu hạn và không âm.")
        components = item.get("components", {})
        if not isinstance(components, dict):
            raise ValueError("Danh sách thành phần kết quả không hợp lệ.")
        for key, part in components.items():
            if not isinstance(key, str):
                raise ValueError("Tên thành phần không hợp lệ.")
            matrix_record(part)
        steps = item.get("steps", [])
        if not isinstance(steps, list) or len(steps) > 38:
            raise ValueError("Danh sách bước giải không hợp lệ.")
        for step in steps:
            if not isinstance(step, dict) or not isinstance(step.get("label"), str):
                raise ValueError("Bước giải thiếu mô tả.")
            frame = matrix_record(step.get("matrix"))
            if frame.sparse or max(frame.shape) > 12:
                raise ValueError("Ma trận minh họa bước giải vượt giới hạn.")
        metrics = item.get("metrics", {})
        if not isinstance(metrics, dict) or any(
                not isinstance(key, str) or type(value) not in (int, float)
                or not math.isfinite(value) for key, value in metrics.items()):
            raise ValueError("Chỉ số kiểm chứng phải là số hữu hạn.")
        previews = item.get("previews", {})
        if not isinstance(previews, dict) or any(
                not isinstance(key, str) or not isinstance(value, str)
                for key, value in previews.items()):
            raise ValueError("Bản xem trước kết quả không hợp lệ.")
        plot = item.get("matrix")
        if plot is not None:
            original = matrix_record(item["a"])
            if (not isinstance(plot, dict) or plot.get("shape") != list(original.shape)
                    or plot.get("nnz") != original.nnz or plot.get("name") != original.name
                    or not isinstance(plot.get("positions"), list)
                    or len(plot["positions"]) > 15000
                    or any(not isinstance(point, list) or len(point) != 2
                           or any(type(v) is not int for v in point)
                           or not 0 <= point[0] < original.shape[0]
                           or not 0 <= point[1] < original.shape[1]
                           for point in plot["positions"])):
                raise ValueError("Dữ liệu trực quan không hợp lệ.")
    editor = payload.get("editor")
    cells = None
    if editor is not None:
        cells = _validate_draft(editor)
        if (not all(isinstance(editor.get(key), str) for key in ("k", "b", "op"))
                or editor["op"] not in operations):
            raise ValueError("Dữ liệu vùng soạn thảo không hợp lệ.")
        if "code" in editor and (not isinstance(editor["code"], str) or len(editor["code"]) > 20_000):
            raise ValueError("Mã thuật toán trong dự án không hợp lệ.")
        if "bDraft" in editor:
            _validate_draft(editor["bDraft"])
    return matrices, payload["runs"], editor, cells

