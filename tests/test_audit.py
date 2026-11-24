"""CP9: audit privasi dan keamanan yang dijaga terus oleh test, bukan hanya dicek sekali.

Membaca kode sumber `src/kaelo` sebagai teks. Bila sebuah aturan memang harus dilanggar,
ubah daftar izin di sini bersama alasannya di docs/DECISIONS.md.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "kaelo"
FILES = sorted(SOURCE.rglob("*.py"))


def code_of(path: Path) -> str:
    """Kode tanpa docstring dan komentar, supaya penjelasan tidak dianggap pelanggaran."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'"""[\s\S]*?"""', "", text)
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


@pytest.mark.parametrize(
    ("pattern", "why"),
    [
        (r"SetWindowsHookEx|GetAsyncKeyState|GetKeyState|GetCursorPos|RegisterRawInput",
         "NFR-05: tanpa hook dan tanpa membaca input global"),
        (r"SendInput|keybd_event|mouse_event|SetCursorPos", "PRD §11.10: Kaelo tidak mengklik"),
        (r"\bsubprocess\b|os\.system|os\.startfile|ShellExecute|CreateProcess",
         "PRD §11.8: tidak menjalankan perintah atau membuka aplikasi"),
        (r"(?<![\w.])eval\(|(?<![\w.])exec\(|__import__\(|compile\(",
         "PRD §11.8: keluaran AI tidak pernah dijalankan"),
        (r"\burllib\b|\brequests\b|\bhttpx\b|\bsocket\b|http\.client",
         "Jaringan hanya lewat google-genai"),
        (r"\bpickle\b|\bshelve\b|\bmarshal\b", "Tidak ada deserialisasi yang bisa menjalankan kode"),
        # Padanan macOS (D-021). Waktu input terakhir (SecondsSinceLastEventType) boleh.
        (r"CGEventTap|addGlobalMonitorForEvents|mouseLocation|CGEventSourceKeyState|IOHIDManager",
         "NFR-05 di Mac: tanpa hook dan tanpa membaca input global"),
        (r"CGEventPost|CGEventCreate(Mouse|Keyboard)Event|AXUIElementPerformAction|CGWarpMouse",
         "PRD §11.10 di Mac: Kaelo tidak mengklik atau mengetik"),
        (r"\bNSTask\b|launchApplication|openApplicationAtURL|openURL|NSAppleScript|osascript",
         "PRD §11.8 di Mac: tidak menjalankan perintah atau membuka aplikasi"),
    ],
)
def test_forbidden_apis_are_absent(pattern: str, why: str) -> None:
    offenders = [p.relative_to(ROOT).as_posix() for p in FILES if re.search(pattern, code_of(p))]

    assert offenders == [], why


def test_only_the_consent_store_writes_files() -> None:
    writers = re.compile(r"write_text|write_bytes|open\([^)]*['\"][wa]|\.mkdir\(|\.unlink\(")
    offenders = [p.relative_to(ROOT).as_posix() for p in FILES if writers.search(code_of(p))]

    assert offenders == ["src/kaelo/tutor/consent_store.py"]


def test_images_are_only_saved_to_memory() -> None:
    # QImage.save hanya ke QBuffer di gemini_provider. Painter.save adalah hal lain.
    saves = [
        (p.relative_to(ROOT).as_posix(), line.strip())
        for p in FILES
        for line in code_of(p).splitlines()
        if re.search(r"\.save\(", line) and "painter.save()" not in line
    ]

    assert saves == [("src/kaelo/ai/gemini_provider.py", 'image.save(buffer, "JPEG", JPEG_QUALITY)')]


def test_logs_never_format_user_content() -> None:
    """Log hanya boleh berisi state, jenis error, angka, dan nama provider (NFR-02)."""
    risky = re.compile(
        r"logger\.\w+\([^)]*\b(goal|question|answer|instruction|title|text|key|image|"
        r"message|conversation)\b"
    )
    offenders = [
        (p.relative_to(ROOT).as_posix(), line.strip())
        for p in FILES
        for line in code_of(p).splitlines()
        if risky.search(line)
    ]

    assert offenders == []


def test_secrets_stay_out_of_git() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in ignored
    assert "/debug/" in ignored
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^GEMINI_API_KEY=\s*$", example, re.MULTILINE)


def test_ai_output_never_reaches_a_rich_text_label() -> None:
    """Teks AI tampil lewat TextLabel (PlainText), tidak pernah sebagai HTML."""
    rich = [
        p.relative_to(ROOT).as_posix()
        for p in FILES
        if re.search(r"Qt\.TextFormat\.(RichText|MarkdownText|AutoText)|setHtml\(", code_of(p))
    ]

    assert rich == []
