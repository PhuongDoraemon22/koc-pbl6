from playwright.sync_api import sync_playwright

from apps.backend.app.core.config import ROOT, WEB_ROOT


def main():
    prototype = next(ROOT.glob("*.html"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.goto(prototype.as_uri(), wait_until="domcontentloaded")
        for output_index, source_index in enumerate((0, 1, 3), start=1):
            svg = page.evaluate(f"K[{source_index}].img")
            asset_page = browser.new_page(viewport={"width": 280, "height": 280}, device_scale_factor=2)
            asset_page.set_content('<style>body{margin:0}svg{display:block;width:256px;height:256px}</style>' + svg)
            asset_page.locator("svg").screenshot(path=str(WEB_ROOT / "static" / "images" / f"creator-{output_index}.png"))
            asset_page.close()
        browser.close()
    print("Exported three prototype illustrations. No database data was created.")


if __name__ == "__main__":
    main()
