"""Menebak aplikasi yang dimaksud dari tujuan yang diketik (R.4, mode otomatis).

Semua di komputer pengguna: tujuan dicocokkan dengan nama proses dan judul jendela yang
terbuka. Tidak ada yang dikirim ke AI dan tidak ada yang di-log (D-014).

Aturan:
- Aplikasi disebut (nama, singkatan seperti "dc", atau situs seperti "youtube" di browser)
  dan hanya satu aplikasi cocok: langsung dipakai. Beberapa jendela aplikasi yang sama:
  yang paling atas, karena itu yang terakhir dipakai.
- Aplikasi disebut tapi belum terbuka: Kaelo memintamu membukanya, tidak membukanya sendiri.
- Aplikasi privat (pengelola password): ditolak.
- Tidak menyebut aplikasi: kalau hanya satu jendela terbuka, itu yang dipakai. Selebihnya
  pengguna memilih, dengan jendela paling atas sudah terpilih.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from kaelo.screen.apps import KNOWN_APPS, app_display_name, app_key, is_private_app
from kaelo.screen.windows import TargetWindow

# Kunci proses ke cara orang menyebutnya. Nama tampilan dari KNOWN_APPS ikut dicocokkan.
ALIASES: dict[str, tuple[str, ...]] = {
    "discord": ("dc", "discord", "diskord"),
    "spotify": ("spotify", "spoti", "spotipy"),
    "obs64": ("obs", "obs studio"),
    "whatsapp": ("wa", "whatsapp", "whatsap", "watsap"),
    "whatsapp.root": ("wa", "whatsapp", "whatsap", "watsap"),
    "chrome": ("chrome", "google chrome"),
    "msedge": ("edge", "microsoft edge"),
    "firefox": ("firefox", "mozilla"),
    "code": ("vscode", "vs code", "visual studio code"),
    "winword": ("word", "ms word", "microsoft word"),
    "excel": ("excel", "ms excel"),
    "powerpnt": ("powerpoint", "ppt"),
    "explorer": ("file explorer", "explorer", "folder"),
    "systemsettings": ("settings", "setting", "pengaturan", "pengaturan windows"),
    "telegram": ("telegram", "tele"),
    "ms-teams": ("teams", "ms teams"),
    "teams": ("teams", "ms teams"),
    "zoom": ("zoom",),
    "steam": ("steam",),
    "steamwebhelper": ("steam",),
    "vlc": ("vlc",),
    "capcut": ("capcut",),
    "figma": ("figma",),
    "canva": ("canva",),
    "notion": ("notion",),
    "notepad": ("notepad",),
    "mspaint": ("paint", "ms paint"),
    "calculatorapp": ("kalkulator", "calculator"),
    # Khusus macOS (kunci dari MAC_APPS). Aplikasi yang juga ada di Windows memakai alias di atas.
    "safari": ("safari",),
    "finder": ("finder", "folder"),
    "macsettings": (
        "settings",
        "setting",
        "pengaturan",
        "pengaturan sistem",
        "system settings",
        "system preferences",
    ),
    "textedit": ("textedit",),
    "preview": ("preview",),
    "terminal": ("terminal",),
}
BROWSERS = frozenset({"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "safari"})
# Situs yang dibuka di browser. Dicocokkan dengan judul jendela browser, hanya di komputer ini.
SITES: dict[str, tuple[str, ...]] = {
    "youtube": ("youtube", "yt"),
    "gmail": ("gmail",),
    "google docs": ("google docs", "gdocs"),
    "google drive": ("google drive", "gdrive"),
    "classroom": ("classroom", "google classroom"),
    "instagram": ("instagram", "ig"),
    "tiktok": ("tiktok",),
    "netflix": ("netflix",),
    "canva": ("canva",),
    "figma": ("figma",),
    "chatgpt": ("chatgpt",),
}
# Kata umum yang juga nama aplikasi. Hanya dipakai bila tidak ada nama yang lebih jelas,
# dan tidak pernah membuat Kaelo menganggap aplikasinya "belum terbuka".
WEAK_NAMES = frozenset(
    {"setting", "settings", "pengaturan", "folder", "explorer", "word", "edge", "zoom",
     "paint", "tele", "excel", "steam", "notepad", "preview"}
)
# Nama aplikasi privat yang mungkin diketik, supaya permintaannya bisa ditolak dengan jelas.
PRIVATE_WORDS = (
    "1password", "bitwarden", "keepass", "keepassxc", "lastpass", "dashlane", "nordpass",
    "enpass", "roboform", "proton pass", "authy", "password manager", "pengelola password",
    "keychain", "akses keychain",
)


class MatchKind(StrEnum):
    FOUND = "found"  # satu aplikasi jelas, boleh langsung mulai
    CHOOSE = "choose"  # pengguna memilih; `target` adalah pilihan awal yang disarankan
    NOT_OPEN = "not_open"  # aplikasi disebut tapi jendelanya tidak ada
    PRIVATE = "private"  # aplikasi yang tidak pernah dilihat Kaelo
    NOTHING_OPEN = "nothing_open"  # tidak ada jendela aplikasi sama sekali


@dataclass(frozen=True)
class AppMatch:
    kind: MatchKind
    target: TargetWindow | None = None
    app_name: str = ""


def _mentions(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(phrase)}(?![\w])", text) is not None


def _names_for(key: str) -> tuple[str, ...]:
    names = list(ALIASES.get(key, ()))
    names.append(key)
    if key in KNOWN_APPS:
        names.append(KNOWN_APPS[key].casefold())
    return tuple(dict.fromkeys(name for name in names if len(name) >= 2))


def _sites_in(goal: str) -> list[str]:
    return [site for site, words in SITES.items() if any(_mentions(goal, w) for w in words)]


def _score(goal: str, target: TargetWindow, sites: list[str]) -> int:
    key = app_key(target.process_name)
    names = _names_for(key)
    if any(_mentions(goal, name) for name in names if name not in WEAK_NAMES):
        return 3
    if key in BROWSERS and sites:
        title = target.title.casefold()
        if any(site in title for site in sites):
            return 2
    if any(_mentions(goal, name) for name in names if name in WEAK_NAMES):
        return 1
    return 0


def _named_app(goal: str) -> str:
    """Aplikasi yang disebut di tujuan walau jendelanya tidak terbuka. '' jika tidak ada."""
    for key in ALIASES:
        if any(_mentions(goal, name) for name in _names_for(key) if name not in WEAK_NAMES):
            return app_display_name(key)
    for site in _sites_in(goal):
        return site.title() if site != "youtube" else "YouTube"
    return ""


def match_target(goal: str, targets: list[TargetWindow]) -> AppMatch:
    """`targets` urut dari jendela paling atas, di Windows maupun macOS."""
    text = " ".join(goal.casefold().split())
    if any(_mentions(text, word) for word in PRIVATE_WORDS):
        return AppMatch(MatchKind.PRIVATE)
    usable = [target for target in targets if not is_private_app(target.process_name)]
    if not usable:
        named = _named_app(text)
        if named:
            return AppMatch(MatchKind.NOT_OPEN, app_name=named)
        return AppMatch(MatchKind.NOTHING_OPEN)

    sites = _sites_in(text)
    scored = [(_score(text, target, sites), index, target) for index, target in enumerate(usable)]
    best = max(score for score, _, _ in scored)
    if best > 0:
        winners = [target for score, _, target in sorted(scored, key=lambda item: item[1])
                   if score == best]
        apps = {app_key(target.process_name) for target in winners}
        first = winners[0]
        name = app_display_name(first.process_name)
        # Kata umum saja ("setting") belum cukup yakin untuk langsung mulai.
        if len(apps) == 1 and best > 1:
            return AppMatch(MatchKind.FOUND, first, name)
        return AppMatch(MatchKind.CHOOSE, first, name)

    named = _named_app(text)
    if named:
        return AppMatch(MatchKind.NOT_OPEN, app_name=named)
    first = usable[0]
    if len({app_key(target.process_name) for target in usable}) == 1:
        return AppMatch(MatchKind.FOUND, first, app_display_name(first.process_name))
    return AppMatch(MatchKind.CHOOSE, first, app_display_name(first.process_name))
