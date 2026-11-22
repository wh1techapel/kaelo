"""Jendela target di proses lain untuk uji klik tembus. Mencatat klik dan scroll ke stdout."""

import sys

from PySide6.QtWidgets import QApplication, QLabel, QWidget


class Target(QWidget):
    def mousePressEvent(self, event):
        print(f"press {event.button().name}", flush=True)

    def wheelEvent(self, event):
        print(f"wheel {event.angleDelta().y()}", flush=True)


app = QApplication(sys.argv)
x, y, w, h = (int(v) for v in sys.argv[1:5])
target = Target()
target.setWindowTitle("QA target")
QLabel("QA target: klik di sini dicatat", target).move(10, 10)
target.setGeometry(x, y, w, h)
target.show()
print("ready", flush=True)
app.exec()
