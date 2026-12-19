import texts.validation as txt

import re, validators
from urllib.parse import urlparse
import emoji


INVISIBLE_CHARS_RE = re.compile(r"[\u200b-\u200d\ufeff\u2800]")
HORIZONTAL_SPACE_RE = re.compile(r"[^\S\n\r]+")
HAS_ALNUM_RE = re.compile(r"[a-zA-Zа-яА-ЯёЁ0-9]")
FORBIDDEN_CHARS_RE = re.compile(r'[^a-zA-Zа-яА-ЯёЁ0-9 \-\(\)!?;"\'«»,./—≈=]')
LINK_OR_MENTION_RE = re.compile(
    r"(https?://\S+|www\.\S+|t\.me/\S+|@[a-zA-Z0-9_]{3,})",
    re.IGNORECASE,
)
CYRILLIC_LOWER_RE = re.compile(r"^[а-яё]")

def normalize_text(text: str, capitalize_leading_ru: bool = True, ensure_trailing_dot: bool = True) -> str:
    """Убирает невидимые символы, схлопывает пробелы и табы, но сохраняет переносы для валидации."""
    cleaned = INVISIBLE_CHARS_RE.sub("", text)
    cleaned = HORIZONTAL_SPACE_RE.sub(" ", cleaned).strip()
    cleaned = cleaned.rstrip(".").strip()

    if ensure_trailing_dot and cleaned:
        if cleaned[-1] != "!" and cleaned[-1] != "?":
            cleaned = f"{cleaned}."

    if capitalize_leading_ru and CYRILLIC_LOWER_RE.match(cleaned):
        cleaned = cleaned[0].upper() + cleaned[1:]

    return cleaned


def validate_text(
    text: str,
    min_len: int,
    max_len: int,
    forbid_links: bool = True,
    forbid_emoji: bool = True,
    forbid_special_chars: bool = True,
) -> str | None:
    """
    Возвращает причину отказа или None,
    если текст прошёл проверку.
    """

    if "\n" in text:
        return txt.NO_NEWLINES

    if forbid_emoji and emoji.emoji_count(text) > 0:
        return txt.NO_EMOJI

    if forbid_links and LINK_OR_MENTION_RE.search(text):
        return txt.NO_LINKS

    if not HAS_ALNUM_RE.search(text):
        return txt.LETTERS_REQUIRED

    if forbid_special_chars and FORBIDDEN_CHARS_RE.search(text):
        return txt.INVALID_CHARACTERS

    if len(text) < min_len:
        return txt.TOO_SHORT.format(min_len=min_len, length=len(text))

    if len(text) > max_len:
        return txt.TOO_LONG.format(max_len=max_len, length=len(text))

    return None


def normalize_portfolio_url(raw_text: str) -> str:
    """Нормализует ссылку на профиль/канал/сайт, включая @username."""
    cleaned = INVISIBLE_CHARS_RE.sub("", raw_text).strip()
    if not cleaned:
        return ""

    if cleaned.startswith("@") and "/" not in cleaned and " " not in cleaned:
        username = cleaned[1:]
        if username:
            return f"https://t.me/{username}"

    return normalize_url(cleaned)


def normalize_url(raw_text: str) -> str:
    """Чистит невидимые символы и добавляет https://, если схема не указана."""
    cleaned = INVISIBLE_CHARS_RE.sub("", raw_text).strip()
    if not cleaned:
        return ""

    # Если юзер написал без схемы (например, github.com/igmunv/myasorubka), добавляем https://
    if "://" not in cleaned and not cleaned.startswith(("http:", "https:")):
        cleaned = f"https://{cleaned}"

    return cleaned


def validate_project_url(url: str, max_len: int = 200) -> str | None:
    """Возвращает причину отказа или None, если ссылка валидна."""
    if not url:
        return txt.LINK_REQUIRED

    if len(url) > max_len:
        return txt.LINK_TOO_LONG.format(max_len=max_len)

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return txt.INVALID_SCHEME

    if not parsed.netloc or "." not in parsed.netloc:
        return txt.INVALID_URL

    try:
        is_valid = bool(validators.url(url))
    except Exception:
        is_valid = False

    if not is_valid:
        return txt.INVALID_URL

    return None