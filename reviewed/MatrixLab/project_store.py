"""Validate a project completely before replacing the current session."""
import math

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
        if (not isinstance(editor, dict)
                or not all(isinstance(editor.get(key), str) for key in ("name", "source", "k", "b", "op"))
                or editor["op"] not in operations or not isinstance(editor.get("raw"), bool)
                or not isinstance(editor.get("sparse"), bool)):
            raise ValueError("Dữ liệu vùng soạn thảo không hợp lệ.")
        # Drafts may intentionally contain invalid numbers; preserve them verbatim.
        if not editor["raw"]:
            cells = editor.get("cells")
            if (not isinstance(cells, list) or not 1 <= len(cells) <= 16
                    or not isinstance(cells[0], list) or not 1 <= len(cells[0]) <= 16
                    or any(not isinstance(row, list) or len(row) != len(cells[0])
                           or any(not isinstance(v, str) for v in row) for row in cells)):
                raise ValueError("Dữ liệu lưới không hợp lệ.")
    return matrices, payload["runs"], editor, cells

