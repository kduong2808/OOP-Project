from __future__ import annotations
import sys
import time
import traceback
import numpy as np
from scipy import sparse
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QThread, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QPlainTextEdit, QTabWidget, QSplitter, QTableView,
    QFileDialog, QMessageBox, QSpinBox, QDoubleSpinBox, QListWidget, QGroupBox)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from .core import DenseMatrix, SparseMatrix, parse_matrix, OPERATIONS
from .storage import MatrixFileService as Files


def format_number(value, precision=7):
    value = complex(value)
    if abs(value.imag) < 1e-14:
        return f'{value.real:.{precision}g}'
    return f'{value.real:.{precision}g}{value.imag:+.{precision}g}j'


class MatrixTableModel(QAbstractTableModel):
    def __init__(self, value, precision=7):
        super().__init__()
        self.value = value.tocsr() if sparse.issparse(value) else np.atleast_2d(value)
        self.precision = precision

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else min(self.value.shape[0], 500)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else min(self.value.shape[1], 100)

    def data(self, index, role=Qt.DisplayRole):
        if index.isValid() and role == Qt.DisplayRole:
            return format_number(self.value[index.row(), index.column()], self.precision)
        if role == Qt.TextAlignmentRole:
            return Qt.AlignCenter

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            return str(section + 1)


class MatrixEditor(QWidget):
    def __init__(self, name):
        super().__init__()
        self.name, self.loaded = name, None
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        for label, handler in [('Nhập tệp', self.import_file), ('Xuất tệp', self.export_file)]:
            button = QPushButton(label)
            button.clicked.connect(handler)
            bar.addWidget(button)
        self.mode = QComboBox()
        self.mode.addItems(['Ma trận đặc', 'Ma trận thưa CSR'])
        bar.addWidget(self.mode)
        layout.addLayout(bar)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText('Mỗi dòng một hàng, số cách nhau bằng dấu cách.\nVí dụ: 4 1\n             1 3')
        self.editor.textChanged.connect(self.clear_loaded)
        layout.addWidget(self.editor)
        self.info = QLabel('Nhập số thực hoặc số phức (ví dụ 2+3j).')
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        generate = QHBoxLayout()
        self.size = QSpinBox(); self.size.setRange(2, 2000); self.size.setValue(5)
        self.density = QDoubleSpinBox(); self.density.setRange(.001, 1); self.density.setDecimals(3); self.density.setValue(.1)
        button = QPushButton('Tạo ngẫu nhiên'); button.clicked.connect(self.generate)
        generate.addWidget(QLabel('Cỡ')); generate.addWidget(self.size)
        generate.addWidget(QLabel('Mật độ')); generate.addWidget(self.density); generate.addWidget(button)
        layout.addLayout(generate)

    def clear_loaded(self):
        self.loaded = None

    def matrix(self):
        if self.loaded is not None:
            if self.mode.currentIndex():
                return self.loaded if isinstance(self.loaded, SparseMatrix) else SparseMatrix(self.loaded.data)
            return DenseMatrix(self.loaded.dense()) if isinstance(self.loaded, SparseMatrix) else self.loaded
        value = parse_matrix(self.editor.toPlainText())
        return SparseMatrix(value.data) if self.mode.currentIndex() else value

    def set_matrix(self, matrix):
        self.mode.setCurrentIndex(int(isinstance(matrix, SparseMatrix)))
        self.editor.setReadOnly(False)
        if np.prod(matrix.shape) <= 2500:
            self.editor.setPlainText('\n'.join(' '.join(format_number(v, 17) for v in row) for row in matrix.dense()))
        else:
            self.editor.setPlainText(f'Ma trận {matrix.shape[0]} × {matrix.shape[1]} đã được nạp.\nXem qua nút “Trực quan A”. Nhập tệp mới hoặc tạo ma trận để thay thế.')
            self.editor.setReadOnly(True)
        self.loaded = matrix
        count = matrix.data.nnz if isinstance(matrix, SparseMatrix) else np.count_nonzero(matrix.data)
        self.info.setText(f'{matrix.shape[0]} × {matrix.shape[1]} · {count:,} phần tử khác 0 · Tỷ lệ số 0: {1-count/np.prod(matrix.shape):.2%}')

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Nhập ma trận', '', 'Ma trận (*.csv *.txt *.mtx *.npz)')
        if path:
            try: self.set_matrix(Files.load(path))
            except Exception as exc: QMessageBox.warning(self, 'Không thể nhập', str(exc))

    def export_file(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Xuất ma trận', f'{self.name}.csv', 'CSV (*.csv);;Matrix Market (*.mtx);;Sparse NPZ (*.npz)')
        if path:
            try: Files.save(path, self.matrix().data)
            except Exception as exc: QMessageBox.warning(self, 'Không thể xuất', str(exc))

    def generate(self):
        n = self.size.value()
        if self.mode.currentIndex():
            value = sparse.random(n, n, density=self.density.value(), format='csr', random_state=42)
            self.set_matrix(SparseMatrix(value + sparse.eye(n) * n))
        else:
            if n > 500:
                QMessageBox.information(self, 'Kích thước', 'Bộ tạo ma trận đặc giới hạn 500 × 500. Chọn CSR cho ma trận lớn.')
                return
            self.set_matrix(DenseMatrix(np.random.default_rng(42).normal(size=(n, n))))


class CalculationWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, operation, a, b, k):
        super().__init__()
        self.operation, self.a, self.b, self.k = operation, a, b, k

    def run(self):
        try:
            start = time.perf_counter()
            result = OPERATIONS[self.operation].execute(self.a, self.b, self.k)
            result.metrics['Thời gian (giây)'] = time.perf_counter() - start
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(f'{type(exc).__name__}: {exc}')


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('MatrixLab • Linear Algebra Studio')
        self.resize(1280, 880)
        self.worker = None
        self.history = []
        self.result = None
        root = QWidget(); self.setCentralWidget(root); layout = QVBoxLayout(root)
        title = QLabel('MatrixLab'); title.setObjectName('title'); layout.addWidget(title)
        layout.addWidget(QLabel('LINEAR ALGEBRA STUDIO  /  Tính toán · Khám phá · Kiểm chứng'))
        toolbar = QHBoxLayout()
        self.operation = QComboBox(); self.operation.addItems(OPERATIONS); toolbar.addWidget(self.operation, 2)
        toolbar.addWidget(QLabel('Số trị riêng thưa k'))
        self.k = QSpinBox(); self.k.setRange(1, 100); self.k.setValue(6); toolbar.addWidget(self.k)
        self.calculate = QPushButton('Tính toán  →'); self.calculate.setObjectName('primary'); self.calculate.clicked.connect(self.run)
        toolbar.addWidget(self.calculate)
        for label, callback in [('Trực quan A', self.plot_input), ('Ví dụ mẫu', self.example)]:
            button = QPushButton(label); button.clicked.connect(callback); toolbar.addWidget(button)
        layout.addLayout(toolbar)
        split = QSplitter(Qt.Vertical); layout.addWidget(split, 1)
        inputs = QSplitter(Qt.Horizontal)
        self.a, self.b = MatrixEditor('A'), MatrixEditor('B')
        for name, editor in [('MA TRẬN A', self.a), ('MA TRẬN B / VẾ PHẢI', self.b)]:
            box = QGroupBox(name); inner = QVBoxLayout(box); inner.addWidget(editor); inputs.addWidget(box)
        split.addWidget(inputs)
        output = QWidget(); out = QVBoxLayout(output)
        self.summary = QLabel('Sẵn sàng. Chọn phép toán và nhấn Tính toán.'); self.summary.setWordWrap(True); out.addWidget(self.summary)
        self.tabs = QTabWidget(); out.addWidget(self.tabs, 1)
        export = QPushButton('Xuất bảng kết quả đang chọn'); export.clicked.connect(self.export_result); out.addWidget(export)
        split.addWidget(output); split.setSizes([360, 420])
        self.statusBar().showMessage('Xử lý cục bộ • Không gửi dữ liệu lên mạng')
        menu = self.menuBar().addMenu('Phiên làm việc')
        for text, callback in [('Lưu phiên…', self.save_session), ('Mở phiên…', self.load_session), ('Lịch sử tính toán', self.show_history), ('Hướng dẫn', self.help)]:
            action = QAction(text, self); action.triggered.connect(callback); menu.addAction(action)
        self.example()

    def example(self):
        self.a.set_matrix(DenseMatrix([[4, 1, 2], [1, 3, 0], [2, 0, 5]]))
        self.b.set_matrix(DenseMatrix([[7], [4], [7]]))

    def run(self):
        try:
            name = self.operation.currentText()
            a = self.a.matrix()
            needs_b = name in ('Giải hệ AX = B', 'Bình phương tối thiểu', 'A + B', 'A − B', 'A × B')
            b = self.b.matrix() if needs_b else None
            if isinstance(a, SparseMatrix) and name in ('LU', 'QR', 'SVD', 'Nghịch đảo', 'Giả nghịch đảo', 'Thống kê'):
                if QMessageBox.question(self, 'Chuyển sang ma trận đặc', 'Phép toán này dùng bộ giải đặc. Tiếp tục chuyển đổi có kiểm soát bộ nhớ?') != QMessageBox.Yes:
                    return
            self.calculate.setEnabled(False)
            self.summary.setText('Đang tính toán… Kết quả trước vẫn có thể xem bên dưới.')
            self.worker = CalculationWorker(name, a, b, self.k.value())
            self.worker.completed.connect(self.display_result)
            self.worker.failed.connect(self.error)
            self.worker.finished.connect(lambda: self.calculate.setEnabled(True))
            self.worker.start()
        except Exception as exc:
            self.error(str(exc))

    def error(self, message):
        self.summary.setText('Không thể hoàn thành phép tính. Kiểm tra dữ liệu và điều kiện của phép toán.')
        QMessageBox.warning(self, 'Thông báo tính toán', message)

    def display_result(self, result):
        self.result = result
        self.tabs.clear()
        details = '  |  '.join(f'{key}: {format_number(value)}' for key, value in result.metrics.items())
        self.summary.setText(result.title + '\n' + result.explanation + '\n' + details + ('\n⚠ ' + '\n'.join(result.warnings) if result.warnings else ''))
        for name, value in result.arrays.items():
            table = QTableView(); table.setModel(MatrixTableModel(value)); table.setAlternatingRowColors(True)
            table.horizontalHeader().setDefaultSectionSize(110)
            table.setProperty('array_name', name)
            self.tabs.addTab(table, name)
        if 'Singular values' in result.arrays:
            figure = Figure(figsize=(5, 3), layout='constrained'); ax = figure.subplots()
            s = result.arrays['Singular values'].ravel(); ax.plot(np.arange(1, len(s)+1), s, 'o-', color='#0f766e')
            ax.set(xlabel='Index', ylabel='Singular value', title='Singular value spectrum'); ax.grid(alpha=.2)
            self.tabs.addTab(FigureCanvasQTAgg(figure), 'Phổ giá trị kỳ dị')
        self.history.append(result)
        self.history = self.history[-20:]
        self.statusBar().showMessage('Hoàn tất • Bảng xem trước tối đa 500 hàng × 100 cột; xuất tệp giữ toàn bộ dữ liệu.')

    def plot_input(self):
        try:
            matrix = self.a.matrix(); value = matrix.data
            figure = Figure(figsize=(6, 4), layout='constrained'); ax = figure.subplots()
            if sparse.issparse(value):
                ax.spy(value, markersize=2, color='#0f766e'); ax.set_title(f'Sparsity pattern · {value.nnz:,} nonzeros')
            else:
                shown = value[:500, :500]
                artist = ax.imshow(np.abs(shown), cmap='viridis', aspect='auto'); figure.colorbar(artist, ax=ax, label='Magnitude')
                ax.set_title('Matrix magnitude (preview up to 500 × 500)')
            ax.set(xlabel='Column (0-based)', ylabel='Row (0-based)')
            self.tabs.addTab(FigureCanvasQTAgg(figure), 'Trực quan A'); self.tabs.setCurrentIndex(self.tabs.count()-1)
        except Exception as exc: self.error(str(exc))

    def export_result(self):
        widget = self.tabs.currentWidget()
        name = widget.property('array_name') if widget else None
        if not name or self.result is None:
            QMessageBox.information(self, 'Xuất kết quả', 'Hãy chọn một tab bảng kết quả.'); return
        path, _ = QFileDialog.getSaveFileName(self, 'Xuất kết quả', name + '.csv', 'CSV (*.csv);;Matrix Market (*.mtx);;Sparse NPZ (*.npz)')
        if path:
            try: Files.save(path, self.result.arrays[name])
            except Exception as exc: self.error(str(exc))

    def save_session(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Lưu phiên', 'session.matrixlab', 'MatrixLab (*.matrixlab)')
        if path:
            try: Files.save_session(path, {'A': self.a.matrix(), 'B': self.b.matrix()}, self.operation.currentText())
            except Exception as exc: self.error(str(exc))

    def load_session(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Mở phiên', '', 'MatrixLab (*.matrixlab)')
        if path:
            try:
                matrices, operation = Files.load_session(path)
                self.a.set_matrix(matrices['A']); self.b.set_matrix(matrices['B']); self.operation.setCurrentText(operation)
            except Exception as exc: self.error(str(exc))

    def show_history(self):
        from PySide6.QtWidgets import QDialog
        dialog = QDialog(self); dialog.setWindowTitle('20 kết quả gần nhất'); dialog.resize(500, 400)
        layout = QVBoxLayout(dialog); listing = QListWidget(); layout.addWidget(listing)
        snapshot = list(self.history)
        for i, result in enumerate(snapshot): listing.addItem(f'{i+1}. {result.title}')
        def choose():
            if listing.currentRow() >= 0:
                self.display_result(snapshot[listing.currentRow()]); dialog.accept()
        listing.itemDoubleClicked.connect(choose)
        dialog.exec()

    def help(self):
        QMessageBox.information(self, 'Hướng dẫn MatrixLab',
            '1. Nhập A theo hàng; số cách nhau bằng dấu cách hoặc dấu phẩy.\n'
            '2. Nhập B khi cộng, trừ, nhân hoặc giải hệ.\n3. Chọn phép toán và nhấn Tính toán.\n'
            '4. Xem các tab kết quả và sai số kiểm chứng.\n\n'
            'CSV: dữ liệu đặc. MTX/NPZ: hỗ trợ dữ liệu thưa.\n'
            'Phiên .matrixlab lưu A, B và lựa chọn phép toán.\n'
            'Số phức dùng j: 2+3j. H là chuyển vị liên hợp.\n'
            'Trị riêng thưa trả về k trị riêng có môđun lớn nhất.\n'
            'Ngẫu nhiên dùng seed 42 để tái lập kết quả.\n'
            'Đóng cửa sổ sau khi tác vụ tính toán hoàn tất.')

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, 'Đang tính toán', 'Vui lòng đợi tác vụ hoàn tất trước khi đóng cửa sổ.')
            event.ignore()
        else: event.accept()


STYLE = '''
QWidget { font-family: "Segoe UI"; font-size: 13px; color: #203349; }
QMainWindow, QDialog { background: #f3f6fa; }
QLabel#title { font-size: 32px; font-weight: 700; color: #0f766e; padding: 4px; }
QPushButton { background: #e4edf3; border: 1px solid #cbd5e1; border-radius: 7px; padding: 8px 14px; }
QPushButton:hover { background: #cce7e2; }
QPushButton#primary { background: #0f766e; color: white; font-weight: 600; }
QPushButton:disabled { background: #cbd5e1; color: #64748b; }
QPlainTextEdit, QTableView, QListWidget { background: white; border: 1px solid #d9e2ec; border-radius: 6px; selection-background-color: #b8ded8; }
QPlainTextEdit { font-family: Consolas; font-size: 14px; padding: 8px; }
QGroupBox { border: 1px solid #d9e2ec; border-radius: 9px; margin-top: 14px; padding-top: 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
QComboBox, QSpinBox, QDoubleSpinBox { background: white; padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; }
QTabBar::tab { padding: 8px 16px; background: #e4edf3; }
QTabBar::tab:selected { background: white; color: #0f766e; }
'''


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion'); app.setStyleSheet(STYLE)
    window = MainWindow(); window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
