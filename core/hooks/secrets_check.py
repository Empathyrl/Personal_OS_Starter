"""Finds text that looks like a secret. One copy, used by the guard hook, the dashboard and the setup wizard.
find_secret(text) returns a label (never the matched text) or None."""
import re

PATTERNS = [
    ("password", re.compile(r"(?i)\b(pass(word|wd|code)?|pwd|pin)\b\s*[:=]\s*\S{3,}")),
    ("password", re.compile(r"(?i)\b(pass(word)?|pwd|passcode)\s+(is|was)\s+(?=\S*\d)\S{3,}")),
    ("api key / secret", re.compile(r"(?i)\b(api[_ -]?key|secret|client[_ -]?secret|access[_ -]?key)\b\s*[:=]\s*\S{8,}")),
    ("token", re.compile(r"(?i)\b(token|bearer)\b\s*[:=]?\s*[A-Za-z0-9_\-.]{20,}")),
    ("provider key", re.compile(r"\b(sk-[A-Za-z0-9_\-]{20,}|xai-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{30,}"
                                r"|xox[abpr]-[A-Za-z0-9\-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{30,})")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("SSN", re.compile(r"\b\d{3}[ -]\d{2}[ -]\d{4}\b")),
    ("tax ID", re.compile(r"\b\d{2}-\d{7}\b")),
    ("9-digit number", re.compile(r"(?<![\d\-/.])\d{9}(?![\d\-/.])")),
]


def find_secret(text):
    """Return the label of the first secret-like pattern in text, or None."""
    if not text or not isinstance(text, str):
        return None
    for label, rx in PATTERNS:
        if rx.search(text):
            return label
    return None
