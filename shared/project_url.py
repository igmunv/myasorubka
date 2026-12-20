"""Stable URL identity, also used to backfill existing projects."""
from urllib.parse import parse_qsl, urlencode, urlsplit
import posixpath


def link_key(value: str) -> str:
    raw = value.strip()
    try:
        url = urlsplit(raw if "://" in raw else "https://" + raw)
        host = (url.hostname or "").rstrip(".").encode("idna").decode().lower().removeprefix("www.")
        port = url.port
    except (ValueError, UnicodeError):
        return raw
    if port and (url.scheme, port) not in {("http", 80), ("https", 443)}:
        host += f":{port}"
    path = posixpath.normpath("/" + url.path.lstrip("/")).rstrip("/")
    parts = path.strip("/").split("/")
    if host == "github.com" and len(parts) >= 2 and parts[0].lower() not in {
        "orgs", "users", "apps", "marketplace", "topics", "features"
    }:
        return host + "/" + "/".join(parts[:2]).lower().removesuffix(".git")
    if host in ("t.me", "telegram.me") and parts[0] and not parts[0].startswith("+"):
        return "t.me/" + parts[0].lower() + ("/" + "/".join(parts[1:]) if len(parts) > 1 else "")
    params = sorted((k, v) for k, v in parse_qsl(url.query, keep_blank_values=True)
                    if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"})
    fragment = "#" + url.fragment if url.fragment.startswith(("/", "!")) else ""
    return host + path + ("?" + urlencode(params) if params else "") + fragment
