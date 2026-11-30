"""Run directly: python tests/ui_smoke.py (requires PySide6)."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop, QTimer
from matrixlab.app import MainWindow, STYLE

app = QApplication([])
app.setStyle('Fusion')
app.setStyleSheet(STYLE)
window = MainWindow()
window.show()
app.processEvents()
window.operation.setCurrentText('SVD')
window.run()
loop = QEventLoop()
window.worker.finished.connect(loop.quit)
QTimer.singleShot(30000, loop.quit)
loop.exec()
app.processEvents()
assert window.result is not None, 'No asynchronous result'
assert window.result.title == 'SVD'
assert window.tabs.count() == 5
assert window.calculate.isEnabled()
window.plot_input()
assert window.tabs.count() == 6
destination = Path(__file__).resolve().parents[1] / 'docs' / 'preview.png'
assert window.grab().save(str(destination))
window.close()
print('UI smoke passed: async SVD, result tables, charts, window lifecycle.')
