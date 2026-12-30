from dataclasses import dataclass
from urllib.parse import urlsplit
import httpx


@dataclass(frozen=True)
class MobileConfig:
    api_url: str = "http://127.0.0.1:8000"
    allow_http: bool = False

    def __post_init__(self):
        try:
            parsed = urlsplit(self.api_url)
            parsed.port
            httpx.URL(self.api_url)
        except (ValueError, httpx.InvalidURL):
            raise ValueError("Địa chỉ hoặc cổng máy chủ chưa hợp lệ.") from None
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
            or any(char.isspace() or ord(char) < 32 for char in self.api_url)
        ):
            raise ValueError(
                "Địa chỉ máy chủ phải là HTTP(S), không kèm tài khoản, đường dẫn hoặc query."
            )
        local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
        if parsed.scheme == "http" and not (local or self.allow_http):
            raise ValueError(
                "Máy chủ cần HTTPS. HTTP ngoài localhost chỉ được bật rõ ràng khi phát triển."
            )
        object.__setattr__(self, "api_url", self.api_url.rstrip("/"))
