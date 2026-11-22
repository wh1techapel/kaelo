"""Jendela target di proses lain untuk uji klik tembus dan capture. Mencatat klik ke stdout.

argv: x y lebar tinggi [judul] [warna]
"""

import sys

from PySide6.QtWidgets import QApplication, QLabel, QWidget


class Target(QWidget):
    def mousePressEvent(self, event):
        print(f"press {event.button().name}", flush=True)

    def wheelEvent(self, event):
        print(f"wheel {event.angleDelta().y()}", flush=True)


app = QApplication(sys.argv)
x, y, w, h = (int(v) for v in sys.argv[1:5])
title = sys.argv[5] if len(sys.argv) > 5 else "QA target"
color = sys.argv[6] if len(sys.argv) > 6 else ""
target = Target()
target.setWindowTitle(title)
if color:
    # Warna polos supaya isi gambar bisa diperiksa per piksel.
    target.setStyleSheet(f"background: {color};")
else:
    QLabel("QA target: klik di sini dicatat", target).move(10, 10)
target.setGeometry(x, y, w, h)
target.show()
print("ready", flush=True)
app.exec()
