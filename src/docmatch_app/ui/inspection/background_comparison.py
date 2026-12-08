"""Qt process bridge; no PDF objects or widgets are shared across processes."""
import pickle
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton
from docmatch_app.app.paths import project_root

class ComparisonCancelled(Exception):
    pass

def compare_in_background(parent, args, kwargs):
    with tempfile.TemporaryDirectory(prefix="docmatch_compare_") as directory:
        root = Path(directory)
        with (root / "request.pkl").open("wb") as stream:
            pickle.dump((args, kwargs), stream)
        process = QProcess(parent)
        class BusyDialog(QDialog):
            def reject(self):
                stop()
        dialog = BusyDialog(parent)
        dialog.setWindowTitle("DocMatch — Pemeriksaan")
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        layout = QVBoxLayout(dialog)
        label = QLabel("Memeriksa dokumen dan OCR…")
        layout.addWidget(label)
        bar = QProgressBar()
        bar.setRange(0, 0)
        layout.addWidget(bar)
        cancel = QPushButton("Batalkan")
        layout.addWidget(cancel)
        timer = QTimer(dialog)
        timer.setSingleShot(True)
        state = {"cancelled": False, "timeout": False, "failed": False}
        def stop():
            state["cancelled"] = True
            cancel.setEnabled(False)
            label.setText("Menunggu proses selesai; hasil akan dibuang…")
        def timeout():
            state["timeout"] = True
            process.kill()
        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                state["failed"] = True
                dialog.done(0)
        def finished(*_):
            dialog.done(0)
        cancel.clicked.connect(stop)
        process.finished.connect(finished)
        process.errorOccurred.connect(failed)
        timer.timeout.connect(timeout)
        # Drain output so a verbose worker cannot grow the Qt buffers indefinitely.
        process.readyReadStandardOutput.connect(process.readAllStandardOutput)
        process.readyReadStandardError.connect(process.readAllStandardError)
        arguments = ["--comparison-worker", directory]
        if not getattr(sys, "frozen", False):
            arguments.insert(0, str(project_root() / "docmatch.py"))
        try:
            process.start(sys.executable, arguments)
            timer.start(600000)
            if process.state() != QProcess.ProcessState.NotRunning:
                dialog.exec()
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(5000)
            if state["timeout"]:
                raise RuntimeError("Pemeriksaan melebihi batas waktu 10 menit.")
            if state["cancelled"]:
                raise ComparisonCancelled()
            if state["failed"] or process.exitCode() != 0 or not (root / "result.pkl").is_file():
                raise RuntimeError("Background worker gagal menjalankan pemeriksaan.")
            with (root / "result.pkl").open("rb") as stream:
                ok, result = pickle.load(stream)
            if not ok:
                raise RuntimeError(result)
            return result
        finally:
            timer.stop()
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(5000)
            dialog.deleteLater()
            process.deleteLater()
