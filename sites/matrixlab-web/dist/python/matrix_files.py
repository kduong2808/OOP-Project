"""Matrix data and file interchange for MatrixLab."""
from dataclasses import dataclass
from itertools import chain
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile
import csv
import math
import re

import numpy as np


@dataclass(frozen=True)
class Matrix:
    name: str
    shape: tuple
    values: tuple
    sparse: bool = False

    @classmethod
    def parse(cls, name, source, sparse):
        lines = _numeric_lines(source)
        first = next(lines, None)
        if first is None:
            raise ValueError("Chưa nhập ma trận.")
        if sparse:
            if len(first) != 2:
                raise ValueError("Dòng đầu COO cần số hàng và số cột.")
            m, n = map(int, first)
            if min(m, n) < 1:
                raise ValueError("Kích thước phải dương.")
            entries = {}
            for index, fields in enumerate(lines, 2):
                if len(fields) != 3:
                    raise ValueError(f"Dòng dữ liệu COO {index} cần hàng, cột và giá trị.")
                row, col, raw = fields
                i, j = int(row)-1, int(col)-1
                if not (0 <= i < m and 0 <= j < n):
                    raise ValueError("Tọa độ ngoài ma trận. Chỉ số bắt đầu từ 1.")
                v = number(raw)
                entries[i, j] = entries.get((i, j), 0) + v
            if not all(math.isfinite(v.real) and math.isfinite(v.imag) for v in entries.values()):
                raise ValueError("Giá trị sau khi cộng tọa độ trùng vượt miền số.")
            return cls(name, (m,n), tuple((i,j,v) for (i,j),v in sorted(entries.items()) if v), True)
        n = len(first)
        values = []
        for i, row in enumerate(chain([first], lines), 1):
            if len(row) != n:
                raise ValueError(f"Dòng {i} có {len(row)} cột, cần {n} cột.")
            parsed = []
            for j, raw in enumerate(row, 1):
                try:
                    parsed.append(number(raw))
                except ValueError as exc:
                    raise ValueError(f"Ô ({i}, {j}) cần một số hữu hạn.") from exc
            values.append(tuple(parsed))
        return cls(name, (len(values),n), tuple(values))

    def source(self):
        if self.sparse:
            return "%d %d" % self.shape + "".join(f"\n{i+1} {j+1} {v}" for i,j,v in self.values)
        return "\n".join(" ".join(map(str,row)) for row in self.values)

    def dense(self):
        m,n = self.shape
        if max(m,n)>900 or m*n>400_000:
            raise ValueError("Vượt giới hạn tính đặc của bản này. Dữ liệu thưa vẫn có thể lưu.")
        if self.sparse:
            a = np.zeros(self.shape, dtype=complex)
            for i,j,v in self.values:
                a[i,j]=v
        else:
            a = np.asarray(self.values)
            if a.dtype.kind in "iub":
                a = a.astype(float)
        return a.real.copy() if not np.any(a.imag) else a.copy()

    def record(self):
        return dict(name=self.name, source=self.source(), sparse=self.sparse)

    @classmethod
    def from_array(cls, name, values):
        values = np.asarray(values)
        if values.ndim < 2:
            values = values.reshape(-1, 1)
        if values.ndim != 2 or not values.size or values.dtype.kind not in "fciub":
            raise ValueError("Cần một ma trận số hai chiều có kích thước dương.")
        if not np.isfinite(values).all():
            raise ValueError("Ma trận chỉ nhận số hữu hạn.")
        if values.dtype.kind == "b":
            values = values.astype(int)
        return cls(name, values.shape, tuple(tuple(row) for row in values.tolist()))

    def nonzeros(self):
        if self.sparse:
            yield from self.values
        else:
            for i, row in enumerate(self.values):
                for j, value in enumerate(row):
                    if value:
                        yield i, j, value

    @property
    def nnz(self):
        return len(self.values) if self.sparse else sum(v!=0 for row in self.values for v in row)


def _numeric_lines(source):
    for index, line in enumerate(source.splitlines(), 1):
        if not line.strip():
            continue
        if "," not in line and "\t" not in line:
            yield line.split()
            continue
        fields = re.split("[,\t]", line)
        if any(not field.strip() for field in fields):
            raise ValueError(f"Dòng {index} có ô trống.")
        yield [word for field in fields for word in field.split()]


def number(raw):
    value = complex(raw.lower().replace("i","j"))
    if not math.isfinite(value.real) or not math.isfinite(value.imag):
        raise ValueError("Ma trận chỉ nhận số hữu hạn.")
    return value.real if value.imag == 0 else value


MATRIX_FILE_TYPES = [("CSV", "*.csv"), ("Matrix Market (tọa độ)", "*.mtx"), ("NumPy NPZ", "*.npz")]
COO_MARKER = "# MatrixLab COO"


def read_csv(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    marked = bool(lines and lines[0].strip() == COO_MARKER)
    sparse = marked or path.name.lower().endswith(".coo.csv")
    records = []
    for line_no, row in enumerate(csv.reader(lines[int(marked):]), 1 + int(marked)):
        if not row:
            continue
        if any(not cell.strip() for cell in row):
            raise ValueError(f"CSV có ô trống tại dòng {line_no}.")
        records.append(" ".join(cell.strip() for cell in row))
    return Matrix.parse(path.stem, "\n".join(records), sparse)


def read_mtx(path):
    with path.open(encoding="utf-8-sig") as stream:
        header = stream.readline().lower().split()
        if len(header) != 5 or header[:3] != ["%%matrixmarket", "matrix", "coordinate"]:
            raise ValueError("MatrixLab đọc MTX dạng coordinate.")
        field, symmetry = header[3:]
        if field not in ("real", "integer", "complex", "pattern") or symmetry not in (
                "general", "hermitian", "symmetric", "skew-symmetric"):
            raise ValueError("Kiểu giá trị hoặc đối xứng MTX chưa được hỗ trợ.")
        rows = (s.split() for s in stream if s.strip() and not s.lstrip().startswith("%"))
        m, n, count = map(int, next(rows, ()))
        if min(m, n) < 1 or count < 0 or (symmetry != "general" and m != n):
            raise ValueError("Kích thước MTX không hợp lệ.")
        coordinates = [f"{m} {n}"]
        seen = 0
        for i_raw, j_raw, *parts in rows:
            i, j = int(i_raw), int(j_raw)
            expected = {"real": 1, "integer": 1, "complex": 2, "pattern": 0}[field]
            if len(parts) != expected:
                raise ValueError(f"Sai số trường tại phần tử MTX thứ {seen+1}.")
            if field == "complex":
                value = complex(*map(float, parts))
            elif field == "pattern":
                value = 1
            else:
                value = int(parts[0]) if field == "integer" else float(parts[0])
            if symmetry != "general" and j > i:
                raise ValueError("MTX đối xứng phải lưu tam giác dưới.")
            if i == j and ((symmetry == "hermitian" and value.imag) or
                           (symmetry == "skew-symmetric" and value)):
                raise ValueError("Phần tử đường chéo trái với tính đối xứng MTX.")
            coordinates.append(f"{i} {j} {value}")
            if symmetry != "general" and i != j:
                reflected = value.conjugate() if symmetry == "hermitian" else value
                if symmetry == "skew-symmetric":
                    reflected = -value
                coordinates.append(f"{j} {i} {reflected}")
            seen += 1
        if seen != count:
            raise ValueError(f"MTX khai báo {count} phần tử nhưng có {seen} dòng.")
    return Matrix.parse(path.stem, "\n".join(coordinates), True)


def read_npz(path):
    with np.load(path, allow_pickle=False) as data:
        if "format" not in data and len(data.files) == 1:
            return Matrix.from_array(path.stem, data[data.files[0]])
        if not {"format", "shape", "row", "col", "data"}.issubset(data.files) or data["format"].item() != b"coo":
            raise ValueError("NPZ cần chứa một mảng số hoặc ma trận thưa định dạng COO.")
        shape, rows, cols, values = (data[key] for key in ("shape", "row", "col", "data"))
        if (shape.shape != (2,) or rows.ndim != 1 or cols.shape != rows.shape or
                values.shape != rows.shape or values.dtype.kind not in "fciu" or
                any(v.dtype.kind not in "iu" for v in (shape, rows, cols))):
            raise ValueError("Cấu trúc COO trong NPZ không hợp lệ.")
        source = [f"{shape[0]} {shape[1]}"]
        source.extend(f"{int(i)+1} {int(j)+1} {v}" for i, j, v in zip(rows, cols, values.tolist()))
        return Matrix.parse(path.stem, "\n".join(source), True)


def read_matrix_file(path):
    path = Path(path)
    readers = {".csv": read_csv, ".mtx": read_mtx, ".npz": read_npz}
    if path.suffix.lower() not in readers:
        raise ValueError("Chọn tệp CSV, MTX hoặc NPZ.")
    try:
        return readers[path.suffix.lower()](path)
    except (BadZipFile, EOFError, TypeError, csv.Error, OverflowError) as exc:
        raise ValueError(f"Tệp ma trận không hợp lệ: {exc}") from exc


def write_matrix_file(matrix, path):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in (".csv", ".mtx", ".npz"):
        raise ValueError("Tên tệp cần có đuôi .csv, .mtx hoặc .npz.")
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
    try:
        if suffix == ".csv":
            prefix = COO_MARKER+"\n" if matrix.sparse else ""
            if not matrix.sparse and path.name.lower().endswith(".coo.csv"):
                raise ValueError("Đuôi .coo.csv dành cho ma trận thưa.")
            tmp.write_text(prefix+matrix.source().replace(" ", ","), encoding="utf-8")
        elif suffix == ".mtx":
            is_complex = any(v.imag for _, _, v in matrix.nonzeros())
            field = "complex" if is_complex else "real"
            with tmp.open("w", encoding="ascii") as stream:
                stream.write(f"%%MatrixMarket matrix coordinate {field} general\n")
                stream.write(f"{matrix.shape[0]} {matrix.shape[1]} {matrix.nnz}\n")
                for i, j, v in matrix.nonzeros():
                    value = f"{v.real} {v.imag}" if is_complex else str(v.real)
                    stream.write(f"{i+1} {j+1} {value}\n")
        else:
            with tmp.open("wb") as stream:
                if matrix.sparse:
                    entries = matrix.values
                    np.savez_compressed(stream, format=b"coo", shape=matrix.shape,
                                        row=np.array([i for i, _, _ in entries], dtype=np.int64),
                                        col=np.array([j for _, j, _ in entries], dtype=np.int64),
                                        data=np.array([v for _, _, v in entries]))
                else:
                    np.savez_compressed(stream, matrix=np.asarray(matrix.values))
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

