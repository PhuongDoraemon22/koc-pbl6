from hashlib import sha256

from .config import WEB_ROOT


def asset_url(path: str) -> str:
    version = sha256((WEB_ROOT / "static" / path).read_bytes()).hexdigest()[:12]
    return f"/static/{path}?v={version}"
