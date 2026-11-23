"""Aplikasi tiruan bergaya pemutar musik gelap, untuk qa_change.py. Proses terpisah.

argv: x y lebar tinggi. Mencetak "ready" lalu letak kontrol dalam pecahan jendela (JSON).

Isinya sengaja sulit untuk detektor perubahan: daftar dengan hover tipis, area video yang
terus berganti warna, jam yang berubah tiap detik, tombol menu yang membuka menu gelap, dan
tombol play kecil yang hanya berganti ikon.
"""

import json
import sys

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

STYLE = """
QWidget { background: #121212; color: #b3b3b3; font-size: 14px; }
QCheckBox { color: white; }
QListWidget { border: none; }
QListWidget::item { padding: 10px; }
QListWidget::item:hover { background: #1f1f1f; }
QPushButton { background: #2a2a2a; color: white; border: none; padding: 8px 16px; }
QPushButton:hover { background: #333333; }
QMenu { background: #282828; color: white; padding: 6px; }
QMenu::item { padding: 8px 24px; }
QMenu::item:selected { background: #3e3e3e; }
"""

app = QApplication(sys.argv)
app.setStyleSheet(STYLE)
x, y, w, h = (int(value) for value in sys.argv[1:5])
window = QWidget()
window.setWindowTitle("Pemutar uji")
root = QHBoxLayout(window)

library = QListWidget()
library.addItems([f"Playlist {index}" for index in range(1, 11)])
library.setFixedWidth(round(w * 0.25))
root.addWidget(library)

column = QVBoxLayout()
top = QHBoxLayout()
top.addStretch()
menu_button = QPushButton("Menu")
menu = QMenu(menu_button)
menu.addAction("Profil")
settings_action = menu.addAction("Pengaturan")
menu.addAction("Bantuan")
menu_button.setMenu(menu)
top.addWidget(menu_button)
column.addLayout(top)

# Halaman pengaturan untuk alur beberapa langkah di qa_cp7.py: Menu, Pengaturan, centang
# Tampilkan lirik, Simpan.
settings = QWidget()
settings_layout = QVBoxLayout(settings)
settings_layout.addWidget(QLabel("Pengaturan"))
lyrics = QCheckBox("Tampilkan lirik")
settings_layout.addWidget(lyrics)
save = QPushButton("Simpan")
saved = QLabel("")
settings_layout.addWidget(save)
settings_layout.addWidget(saved)
settings.setVisible("--settings" in sys.argv)
column.addWidget(settings)
settings_action.triggered.connect(settings.show)
save.clicked.connect(
    lambda: saved.setText("Tersimpan. Lirik ditampilkan." if lyrics.isChecked() else "Tersimpan.")
)

video = QLabel()
video.setFixedSize(round(w * 0.35), round(h * 0.3))
colors = ["#5a3a8a", "#3a8a6a"]
video.setStyleSheet(f"background: {colors[0]};")
column.addWidget(video)
column.addStretch()

bar = QHBoxLayout()
clock = QLabel("0:00")
bar.addWidget(clock)
bar.addStretch()
# Mirip tombol Spotify: lingkaran 32 px, ikon sekitar setengahnya.
play = QPushButton("▶")
play.setFixedSize(32, 32)
play.setStyleSheet(
    "QPushButton { background: white; color: black; border-radius: 16px; font-size: 16px;"
    " padding: 0; }"
)
play.clicked.connect(lambda: play.setText("■" if play.text() == "▶" else "▶"))
bar.addWidget(play)
bar.addStretch()
column.addLayout(bar)
root.addLayout(column)

state = {"tick": 0}


def animate() -> None:
    state["tick"] += 1
    video.setStyleSheet(f"background: {colors[state['tick'] % 2]};")


def count() -> None:
    seconds = int(clock.text().split(":")[1]) + 1
    clock.setText(f"0:{seconds:02d}")


QTimer(window, timeout=animate, interval=500).start()
QTimer(window, timeout=count, interval=1000).start()

window.setGeometry(x, y, w, h)
window.show()


def report() -> None:
    # Pecahan terhadap frame jendela (termasuk title bar), sama seperti rect yang dipakai Kaelo.
    frame = window.frameGeometry()

    def spot(widget: QWidget, local) -> list[float]:  # noqa: ANN001
        point = widget.mapToGlobal(local) - frame.topLeft()
        return [point.x() / frame.width(), point.y() / frame.height()]

    row_rect = library.visualItemRect(library.item(2))
    play_top = spot(play, play.rect().topLeft())
    print("ready", flush=True)
    print(json.dumps({
        "menu": spot(menu_button, menu_button.rect().center()),
        "menu_box": spot(menu_button, menu_button.rect().topLeft())
        + [menu_button.width() / frame.width(), menu_button.height() / frame.height()],
        "play": spot(play, play.rect().center()),
        "row": spot(library.viewport(), row_rect.center()),
        "play_box": play_top + [play.width() / frame.width(), play.height() / frame.height()],
        "empty": spot(window, window.rect().center() + QPoint(0, window.height() // 4)),
        # Kotak centang dan labelnya saja, seperti kotak yang biasa ditunjuk Gemini. Lebar
        # widget-nya sendiri selebar kolom, dan klik di ruang kosong tidak mencentang.
        "lyrics": spot(lyrics, QPoint(9, lyrics.height() // 2)),
        "lyrics_box": spot(lyrics, lyrics.rect().topLeft())
        + [lyrics.sizeHint().width() / frame.width(), lyrics.height() / frame.height()],
        "save": spot(save, save.rect().center()),
        "save_box": spot(save, save.rect().topLeft())
        + [save.width() / frame.width(), save.height() / frame.height()],
    }), flush=True)


QTimer.singleShot(500, report)
app.exec()
