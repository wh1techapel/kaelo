"""Nama aplikasi yang ramah dibaca, dari nama proses. Tanpa Win32, tanpa judul jendela.

Dipakai untuk tahap berpikir ("Melihat jendela Spotify") dan tanda "Kaelo melihat ...".
Judul jendela tidak dipakai karena bisa berisi data pribadi (D-014).
"""

import re

# Nama proses (huruf kecil, tanpa .exe) ke nama yang dikenal pengguna.
KNOWN_APPS = {
    "obs64": "OBS Studio",
    "obs32": "OBS Studio",
    "spotify": "Spotify",
    "discord": "Discord",
    "discordptb": "Discord",
    "discordcanary": "Discord",
    "chrome": "Chrome",
    "msedge": "Edge",
    "firefox": "Firefox",
    "brave": "Brave",
    "opera": "Opera",
    "code": "VS Code",
    "notepad": "Notepad",
    "explorer": "File Explorer",
    "winword": "Word",
    "excel": "Excel",
    "powerpnt": "PowerPoint",
    "onenote": "OneNote",
    "outlook": "Outlook",
    "olk": "Outlook",
    "ms-teams": "Teams",
    "teams": "Teams",
    "zoom": "Zoom",
    "whatsapp": "WhatsApp",
    "whatsapp.root": "WhatsApp",
    "telegram": "Telegram",
    "steam": "Steam",
    "steamwebhelper": "Steam",
    "vlc": "VLC",
    "systemsettings": "Pengaturan Windows",
    "mspaint": "Paint",
    "photoshop": "Photoshop",
    "figma": "Figma",
    "canva": "Canva",
    "capcut": "CapCut",
    "notion": "Notion",
    "slack": "Slack",
    "windowsterminal": "Terminal",
    "calculatorapp": "Kalkulator",
}


def app_key(process_name: str) -> str:
    """Kunci pembanding: huruf kecil tanpa .exe. 'Spotify.exe' menjadi 'spotify'."""
    name = process_name.strip().lower()
    return name.removesuffix(".exe")


def app_display_name(process_name: str) -> str:
    """'Spotify.exe' menjadi 'Spotify'. Proses tak dikenal: nama prosesnya dirapikan."""
    key = app_key(process_name)
    if not key:
        return "aplikasi pilihanmu"
    if key in KNOWN_APPS:
        return KNOWN_APPS[key]
    return key[:1].upper() + key[1:]


# D-016: aplikasi yang tidak pernah dilihat Kaelo, walau pengguna memintanya. Pengelola
# password dan layar keamanan Windows bisa menampilkan rahasia yang tidak boleh terkirim.
PRIVATE_APPS = frozenset(
    {
        "1password",
        "bitwarden",
        "keepass",
        "keepassxc",
        "lastpass",
        "dashlane",
        "enpass",
        "nordpass",
        "keeper",
        "roboform",
        "protonpass",
        "proton pass",
        "authy",
        "authy desktop",
        "credentialuibroker",
        "consent",  # dialog UAC
        "logonui",
        "lockapp",
    }
)


def is_private_app(process_name: str) -> bool:
    return app_key(process_name) in PRIVATE_APPS


# CP9 (PRD §11.6): judul jendela yang menandakan layar login, password, atau pembayaran.
# Judul hanya dibaca di komputer ini dan tidak pernah dikirim atau di-log (D-014). Ini usaha
# terbaik: banyak aplikasi tidak mengubah judulnya saat menampilkan layar login.
SENSITIVE_WORDS = (
    "password",
    "kata sandi",
    "sandi",
    "sign in",
    "sign-in",
    "signin",
    "log in",
    "login",
    "log on",
    "otp",
    "kode verifikasi",
    "verification code",
    "two-factor",
    "2fa",
    "authentication",
    "autentikasi",
    "authenticator",
    "payment",
    "pembayaran",
    "checkout",
    "credit card",
    "kartu kredit",
    "internet banking",
)


def looks_sensitive(title: str) -> bool:
    text = " ".join(title.casefold().split())
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in SENSITIVE_WORDS)
