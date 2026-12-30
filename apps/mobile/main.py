"""Desktop entrypoint and Buildozer main.py; no root .env or Supabase secrets are loaded."""

import argparse
import os
import logging
from pathlib import Path

os.environ.setdefault("KIVY_NO_ARGS", "1")
os.environ.setdefault("KIVY_NO_FILELOG", "1")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
if "ANDROID_ARGUMENT" not in os.environ:
    os.environ.setdefault(
        "KIVY_HOME", str(Path(__file__).resolve().parents[2] / ".local/kivy")
    )


def main():
    parser = argparse.ArgumentParser(description="KOC.AI mobile Python client")
    parser.add_argument(
        "--api-url",
        default=os.environ.get("KOC_MOBILE_API_URL", "http://127.0.0.1:8000"),
    )
    parser.add_argument(
        "--allow-http",
        action="store_true",
        help="Allow non-local HTTP only for development.",
    )
    args = parser.parse_args()
    from kivy.config import Config

    Config.set("graphics", "width", "420")
    Config.set("graphics", "height", "880")
    Config.set("graphics", "minimum_width", "320")
    Config.set("graphics", "minimum_height", "560")
    from koc_ai_mobile.config import MobileConfig
    from koc_ai_mobile.app import MobileApp

    MobileApp(MobileConfig(args.api_url, allow_http=args.allow_http)).run()


if __name__ == "__main__":
    main()
