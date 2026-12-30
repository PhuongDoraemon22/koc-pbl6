"""Prepare bundled web fonts, clay artwork, photo and Lucide icons for mobile."""

import shutil
import ssl
from pathlib import Path
from urllib.request import urlopen

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "apps/mobile/koc_ai_mobile/assets"
ICONS = [
    "search",
    "arrow-left",
    "arrow-right",
    "chevron-left",
    "chevron-right",
    "refresh-cw",
    "eye",
    "eye-off",
    "settings",
    "log-out",
    "bell",
    "megaphone",
    "user-round",
    "circle-check",
    "circle-alert",
    "calendar-days",
    "clipboard-list",
    "wifi-off",
]


def main():
    fonts = ASSETS / "fonts"
    fonts.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(
        ROOT / "apps/web/static/fonts/Nunito-OFL.txt", fonts / "Nunito-OFL.txt"
    )
    # SDL2 does not choose variable-font weights; bundle static instances.
    for name, weight in (("Nunito-SemiBold.ttf", 600), ("Nunito-ExtraBold.ttf", 800)):
        with TTFont(ROOT / "apps/web/static/fonts/Nunito-Variable.ttf") as font:
            instance = instantiateVariableFont(font, {"wght": weight})
            instance.save(fonts / name)
    for name in ["BeVietnamPro-Regular.ttf", "BeVietnamPro-Bold.ttf", "OFL.txt"]:
        path = fonts / name
        if not path.exists():
            url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/bevietnampro/{name}"
            with urlopen(
                url, context=ssl.create_default_context(), timeout=30
            ) as response:
                path.write_bytes(response.read())
    photos = ASSETS / "images"
    photos.mkdir(exist_ok=True)
    shutil.copyfile(
        ROOT / "apps/web/static/images/clay-creator-v1.png",
        photos / "clay-creator-v1.png",
    )
    shutil.copyfile(
        ROOT / "apps/web/static/images/creator-recording-photo.jpg",
        photos / "creator-recording.jpg",
    )
    icons = ASSETS / "icons"
    icons.mkdir(exist_ok=True)
    license_file = icons / "LICENSE.txt"
    if not license_file.exists():
        with urlopen(
            "https://raw.githubusercontent.com/lucide-icons/lucide/main/LICENSE",
            context=ssl.create_default_context(),
            timeout=30,
        ) as response:
            license_file.write_bytes(response.read())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(
            viewport={"width": 64, "height": 64}, device_scale_factor=1
        )
        page.set_content(
            '<style>body{margin:0;background:transparent}svg{display:block;width:48px;height:48px;padding:8px}</style><div id="icon"></div>'
        )
        page.add_script_tag(path=str(ROOT / "apps/web/static/js/lucide.min.js"))
        for icon in ICONS:
            page.evaluate(
                """name => {
              document.querySelector('#icon').innerHTML=`<i data-lucide="${name}"></i>`;
              lucide.createIcons({attrs:{stroke:'white','stroke-width':2}});
            }""",
                icon,
            )
            page.screenshot(path=str(icons / f"{icon}.png"), omit_background=True)
        browser.close()
    print(
        "Prepared web fonts, clay artwork, inspiration photo and 18 Lucide icons. No business data used."
    )


if __name__ == "__main__":
    main()
