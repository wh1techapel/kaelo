"""Nama aplikasi yang ramah dibaca, dari identitas proses. Tanpa API sistem, tanpa judul.

Identitas di Windows adalah nama file program (`spotify.exe`), di macOS bundle ID
(`com.spotify.client`, D-021). `app_key` menyatukan keduanya ke satu kunci, jadi nama
tampilan, alias, dan daftar aplikasi privat cukup ditulis sekali.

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
    # Khusus macOS. Kunci dari MAC_APPS.
    "safari": "Safari",
    "finder": "Finder",
    "macsettings": "Pengaturan Sistem",
    "textedit": "TextEdit",
    "preview": "Preview",
    "terminal": "Terminal",
    "keychainaccess": "Keychain Access",
    "passwords": "Passwords",
}

# Bundle ID macOS (huruf kecil) ke kunci di atas. Aplikasi yang juga ada di Windows memakai
# kunci Windows-nya (Word di Mac menjadi "winword"), supaya alias dan nama cukup satu.
# Bundle yang tidak ada di sini tetap dipakai apa adanya sebagai kunci.
MAC_APPS = {
    "com.apple.safari": "safari",
    "com.apple.finder": "finder",
    "com.apple.systempreferences": "macsettings",  # System Settings di macOS 13 juga
    "com.apple.textedit": "textedit",
    "com.apple.preview": "preview",
    "com.apple.calculator": "calculatorapp",
    "com.apple.terminal": "terminal",
    "com.apple.keychainaccess": "keychainaccess",
    "com.apple.passwords": "passwords",
    "com.apple.securityagent": "securityagent",  # dialog password dan Touch ID sistem
    "com.apple.loginwindow": "loginwindow",
    "com.google.chrome": "chrome",
    "org.mozilla.firefox": "firefox",
    "com.microsoft.edgemac": "msedge",
    "com.brave.browser": "brave",
    "com.operasoftware.opera": "opera",
    "com.microsoft.vscode": "code",
    "com.obsproject.obs-studio": "obs64",
    "com.spotify.client": "spotify",
    "com.hnc.discord": "discord",
    "net.whatsapp.whatsapp": "whatsapp",
    "ru.keepcoder.telegram": "telegram",
    "org.telegram.desktop": "telegram",
    "us.zoom.xos": "zoom",
    "com.microsoft.word": "winword",
    "com.microsoft.excel": "excel",
    "com.microsoft.powerpoint": "powerpnt",
    "com.microsoft.outlook": "outlook",
    "com.microsoft.teams2": "ms-teams",
    "com.microsoft.teams": "teams",
    "com.figma.desktop": "figma",
    "com.tinyspeck.slackmacgap": "slack",
    "notion.id": "notion",
    "org.videolan.vlc": "vlc",
    "com.valvesoftware.steam": "steam",
    "com.1password.1password": "1password",
    "com.agilebits.onepassword7": "1password",
    "com.bitwarden.desktop": "bitwarden",
    "org.keepassxc.keepassxc": "keepassxc",
    "com.lastpass.lastpassmacdesktop": "lastpass",
}


def app_key(process_name: str) -> str:
    """Kunci pembanding: huruf kecil tanpa .exe. 'Spotify.exe' dan 'com.spotify.client'
    sama-sama menjadi 'spotify'."""
    name = process_name.strip().lower().removesuffix(".exe")
    return MAC_APPS.get(name, name)


def app_display_name(process_name: str) -> str:
    """'Spotify.exe' menjadi 'Spotify'. Proses tak dikenal: nama prosesnya dirapikan,
    bundle ID tak dikenal memakai bagian terakhirnya ('com.contoh.editor' jadi 'Editor')."""
    key = app_key(process_name)
    if not key:
        return "aplikasi pilihanmu"
    if key in KNOWN_APPS:
        return KNOWN_APPS[key]
    if key.count(".") >= 2 and " " not in key:
        key = key.rsplit(".", 1)[-1]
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
        # macOS: Keychain Access, aplikasi Passwords, dialog password sistem, layar login.
        "keychainaccess",
        "passwords",
        "securityagent",
        "loginwindow",
    }
)


def is_private_app(process_name: str) -> bool:
    return app_key(process_name) in PRIVATE_APPS


# CP9 (PRD §11.6): judul jendela yang menandakan layar login, password, atau pembayaran.
# Judul hanya dibaca di komputer ini dan tidak pernah dikirim atau di-log (D-014). Ini usaha
# terbaik: banyak aplikasi tidak mengubah judulnya saat menampilkan layar login.
SENSITIVE_WORDS = (
    "password",
    "passwords",
    "keychain",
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
