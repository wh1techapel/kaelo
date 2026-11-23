"""Nama aplikasi yang ramah dibaca, dari nama proses. Tanpa Win32, tanpa judul jendela.

Dipakai untuk tahap berpikir ("Melihat jendela Spotify") dan tanda "Kaelo melihat ...".
Judul jendela tidak dipakai karena bisa berisi data pribadi (D-014).
"""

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
