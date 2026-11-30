"""Run numerical and desktop integration smoke checks."""
import csv
import json
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import tkinter as tk

import numpy as np

from app import App, Matrix, OPERATIONS, calculate
from matrix_files import read_matrix_file, write_matrix_file


def check_algorithms():
    a = Matrix.parse("A", "0 1\n1 1", False)
    b = Matrix.parse("B", "1 2\n2 3", False)
    for op in ("LU", "QR", "SVD", "Trị riêng", "Giải AX = B"):
        result, metrics, _, _ = calculate(op, a, b)
        assert max(metrics.values()) < 1e-10, (op, metrics)
        if op == "Giải AX = B":
            np.testing.assert_allclose(result["Nghiệm X"], [[1, 1], [1, 2]])
    rot = Matrix.parse("R", "0 -1\n1 0", False)
    assert set(calculate("Trị riêng", rot)[0]["Trị riêng"]) == {1j, -1j}
    coo = Matrix.parse("S", "3 3\n1 1 2\n1 1 -2\n2 2 5", True)
    assert coo.nnz == 1
    assert np.isclose(calculate("SVD", coo, k=1)[0]["Giá trị kỳ dị"][0], 5)
    print("PASS: LU, QR, SVD, eigenvalues including complex, multiple RHS and COO.")


def check_files(directory):
    for sparse, source in ((False, "1.25 1j\n-2 0"), (True, "100000 200000\n5 8 1j"),
                           (True, "5 3")):
        matrix = Matrix.parse("A", source, sparse)
        for extension in ("csv","npz","mtx"):
            path = directory / f"A.{extension}"
            write_matrix_file(matrix, path)
            imported = read_matrix_file(path)
            assert imported.shape == matrix.shape
            assert tuple(imported.nonzeros()) == tuple(matrix.nonzeros())
            assert imported.sparse == (sparse or extension == "mtx")
    path = directory / "hermitian.mtx"
    path.write_text("%%MatrixMarket matrix coordinate complex hermitian\n2 2 2\n1 1 2 0\n2 1 0 -1\n")
    np.testing.assert_allclose(read_matrix_file(path).dense(), [[2,1j],[-1j,0]])
    print("PASS: CSV, coordinate MTX and NPZ round trips, including empty and large sparse matrices.")


def run_and_wait(ui):
    ui.run_btn.invoke()
    deadline = time.monotonic() + 15
    while ui.worker is not None and time.monotonic() < deadline:
        ui.root.update()
        time.sleep(.015)
    assert ui.worker is None and ui.runs[-1]["status"] == "Hoàn tất", ui.runs[-1:]


def check_toolbar(directory):
    root = tk.Tk()
    ui = App(root)
    try:
        root.update()
        for size in ("1000x680","1280x720"):
            root.geometry(size)
            root.update()
            assert all(b.winfo_ismapped() and b.winfo_rootx()+b.winfo_width() <= root.winfo_rootx()+root.winfo_width()
                       for b in ui.toolbar.values())
        assert ui.toolbar["Xuất báo cáo"].instate(["disabled"])
        original = ui.current()
        ui.select_cell(1,1)
        with patch.object(root,"clipboard_get",return_value="1\t2\n3\tx"), patch("app.messagebox.showerror") as error:
            ui.paste_region_btn.invoke()
            assert "(2, 2)" in error.call_args.args[1] and ui.current() == original
        with patch.object(root,"clipboard_get",return_value="6\t1\n1\t8"):
            ui.paste_region_btn.invoke()
        np.testing.assert_array_equal(ui.current().dense()[1:,1:],[[6,1],[1,8]])
        ui.load_editor(original)
        with patch.object(root,"clipboard_get", return_value="# MatrixLab COO\n8 10\n2 4 -1j"):
            ui.paste_input()
        root.update()
        assert ui.current().sparse and ui.current().shape == (8,10)
        with patch.object(root,"clipboard_clear"), patch.object(root,"clipboard_append") as copied:
            ui.copy_input()
            assert copied.call_args.args[0].startswith("# MatrixLab COO\n8 10")
        ui.load_editor(original)
        root.update()
        ui.b.set("A")
        for op in OPERATIONS:
            ui.op.set(op)
            run_and_wait(ui)
            assert ui.displayed_run["op"] == op
            assert ui.component.get() in ui.displayed_run["components"]
        assert "Tái dựng" in ui.views["Kiểm chứng"].get("1.0","end")
        ui.component.set("L")
        with patch("app.simpledialog.askstring", return_value="L1"):
            ui.store_result_btn.invoke()
        np.testing.assert_allclose(ui.matrices["L1"].dense(), np.linalg.cholesky(ui.current().dense()))
        export = directory / "L1.csv"
        with patch("app.filedialog.asksaveasfilename", return_value=str(export)):
            ui.export_result_btn.invoke()
        np.testing.assert_array_equal(read_matrix_file(export).dense(),ui.matrices["L1"].dense())

        ui.run_btn.invoke()
        assert ui.cancel_btn.instate(["!disabled"]) and ui.toolbar["Mở dự án"].instate(["disabled"])
        with patch("app.messagebox.askyesno",return_value=True):
            ui.cancel_btn.invoke()
        assert ui.worker is None and ui.runs[-1]["status"] == "Đã hủy"
        assert ui.export_result_btn.instate(["disabled"])

        with patch("app.filedialog.askopenfilename",return_value=str(export)):
            ui.toolbar["Nhập ma trận"].invoke()
        assert ui.name.get() == "L1_1"
        with patch("app.simpledialog.askstring",return_value="TamGiac"):
            ui.rename_matrix()
        assert "TamGiac" in ui.matrices and "L1_1" not in ui.matrices
        ui.select_cell(1,1)
        old = ui.current().dense()
        ui.clear_cell_btn.invoke()
        old[1,1] = 0
        np.testing.assert_array_equal(ui.current().dense(),old)
        ui.expand_btn.invoke()
        assert ui.expand_btn.cget("text") == "Thu gọn"
        ui.expand_btn.invoke()
        assert ui.expand_btn.cget("text") == "Mở rộng"
        path = directory / "draft.npz"
        with patch("app.filedialog.asksaveasfilename",return_value=str(path)):
            ui.toolbar["Xuất ma trận"].invoke()
        np.testing.assert_array_equal(read_matrix_file(path).dense(),old)
        project = directory / "sample.matrixlab"
        with patch("app.filedialog.asksaveasfilename",return_value=str(project)):
            ui.toolbar["Lưu dự án"].invoke()
        assert project.exists()
        ui.toolbar["Dự án mới"].invoke()
        assert not ui.matrices and ui.displayed_run is None
        with patch("app.filedialog.askopenfilename",return_value=str(project)):
            ui.toolbar["Mở dự án"].invoke()
        np.testing.assert_array_equal(ui.current().dense(),old)
        assert ui.name.get() == "TamGiac" and ui.runs[-1]["status"] == "Đã hủy"
        library_tab = ui.history.master
        library_tab.master.select(library_tab)
        root.update()
        ui.history.selection_clear(0,"end")
        ui.history.selection_set(0)
        ui.history.event_generate("<<ListboxSelect>>");root.update()
        first = ui.runs[0]
        assert ui.displayed_run is first, (ui.history.curselection(),ui.displayed_run["op"])
        ui.component.set("U")
        np.testing.assert_array_equal(ui.selected_result().dense(), np.triu(ui.selected_result().dense()))
        for extension in ("html","csv"):
            report = directory / f"report.{extension}"
            with patch("app.filedialog.asksaveasfilename",return_value=str(report)):
                ui.toolbar["Xuất báo cáo"].invoke()
            assert first["id"] in report.read_text(encoding="utf-8")
        with report.open(encoding="utf-8-sig",newline="") as stream:
            assert list(csv.reader(stream))[1][1] == "LU"
        legacy = directory / "old.matrixlab"
        payload = json.loads(project.read_text(encoding="utf-8"))
        del payload["editor"]
        for run in payload["runs"]:
            del run["components"]
        legacy.write_text(json.dumps(payload),encoding="utf-8")
        with patch("app.filedialog.askopenfilename",return_value=str(legacy)):
            ui.toolbar["Mở dự án"].invoke()
        assert len(ui.runs) == len(OPERATIONS)+1
        assert ui.store_result_btn.instate(["disabled"])
        ui.input_tabs.select(1)
        root.update()
        ui.editor.delete("1.0","end")
        ui.editor.insert("1.0","2 3\n1 3 -2j")
        ui.sparse.set(True)
        ui.editor.focus_force()
        root.update()
        ui.editor.event_generate("<Control-s>")
        root.update()
        draft = json.loads(legacy.read_text(encoding="utf-8"))["editor"]
        assert draft["sparse"] and draft["source"] == "2 3\n1 3 -2j"
        start_zoom=ui.zoom
        ui.editor.event_generate("<Control-Shift-minus>")
        root.update()
        assert ui.zoom==start_zoom-1
        ui.editor.event_generate("<Control-0>")
        root.update()
        assert ui.zoom==0
        ui.editor.event_generate("<Control-n>")
        root.update()
        assert not ui.matrices
        root.focus_force()
        with patch("app.filedialog.askopenfilename",return_value=str(legacy)):
            root.event_generate("<Control-o>")
            root.update()
        assert ui.current().sparse and ui.current().nnz==1
        print("PASS: all 15 operations, both toolbars, cancellation, history, reports, drafts and legacy projects.")
    finally:
        if ui.worker is not None:
            ui.stop_worker()
        root.destroy()


if __name__ == "__main__":
    check_algorithms()
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        check_files(directory)
        check_toolbar(directory)

