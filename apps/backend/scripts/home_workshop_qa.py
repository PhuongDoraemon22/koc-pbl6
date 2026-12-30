"""Read-only homepage checks for the creative workshop, including real PNG export."""

import json
import struct

from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT


BASE = "http://127.0.0.1:8000"
OUTPUT = ROOT / "test-results" / "home-workshop"


def check_layout(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"Horizontal overflow at {page.viewport_size}"
    for selector in ("#workshop-title", ".workshop-intro", ".artboard-topline", ".artboard-toolbar", ".mood-options"):
        assert page.locator(selector).evaluate("element => element.scrollWidth <= element.clientWidth + 1"), selector
    assert page.locator("canvas").evaluate("element => Math.abs(element.clientWidth - element.clientHeight) <= 1")
    assert page.locator("canvas").evaluate("element => Number(element.dataset.textWidth) <= Number(element.dataset.textAreaWidth) + 1")
    assert page.locator("canvas").evaluate("element => Number(element.dataset.textBottom) < 490")
    output = page.locator(".workshop-output").bounding_box()
    controls = page.locator(".workshop-copy").bounding_box()
    assert page.locator(".workshop-output").evaluate("element => element.nextElementSibling.matches('.workshop-copy')"), "Reading order differs from the preview-first layout"
    if page.viewport_size["width"] <= 800:
        assert output["y"] + output["height"] <= controls["y"], "Mobile controls overlap the poster"
    else:
        assert output["x"] + output["width"] <= controls["x"], "Desktop controls overlap the poster"
    pixels = page.locator("canvas").evaluate("""element => {
        const data = element.getContext('2d').getImageData(0, 0, 1080, 1080).data;
        const colors = new Set();
        let opaque = 0;
        for (let i = 0; i < data.length; i += 400) {
            colors.add(`${data[i]},${data[i + 1]},${data[i + 2]}`);
            if (data[i + 3] === 255) opaque++;
        }
        return { colors: colors.size, opaque };
    }""")
    assert pixels["colors"] > 30 and pixels["opaque"] > 10000, pixels


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    errors = []
    writes = []
    screenshots = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: writes.append(request.url) if request.method not in ("GET", "HEAD") else None)
        page.goto(BASE)
        workshop = page.locator("[data-workshop]")
        expect(workshop).to_have_attribute("data-state", "ready")
        page.locator(".hero-stamp").click()
        expect(page.locator("#workshop-title")).to_be_in_viewport()
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(700)
        page.locator(".hero-workshop-link").click()
        expect(page.locator("#workshop-title")).to_be_in_viewport()
        page.wait_for_timeout(600)
        initial = page.locator("canvas").evaluate("element => element.toDataURL()")
        for width, height in ((1440, 900), (1920, 1080), (1024, 768), (768, 1024), (390, 844), (320, 740)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(300)
            page.locator("#xuong-y-tuong").evaluate("element => element.scrollIntoView({block: 'start'})")
            page.wait_for_timeout(700)
            for mood in ("connect", "bold", "different"):
                page.locator(f'input[value="{mood}"]').check()
                expect(workshop).to_have_attribute("data-mood", mood)
                check_layout(page)
                if width in (1440, 390, 320):
                    # Section screenshots include both controls and preview on mobile.
                    workshop.screenshot(path=str(OUTPUT / f"workshop-{mood}-{width}.png"))
                    screenshots += 1
            page.locator('input[value="connect"]').check()

        page.set_viewport_size({"width": 1440, "height": 900})
        page.locator("#campaign-line").fill("Một thương hiệu mới, một câu chuyện rất riêng.")
        expect(page.locator("canvas")).to_have_attribute("aria-label", "Poster minh hoạ: Một thương hiệu mới, một câu chuyện rất riêng. Phong cách gần gũi. Có dấu ấn Đúng chất.")
        personalized = page.locator("canvas").evaluate("element => element.toDataURL()")
        assert personalized != initial
        for value in ("W" * 60, "Đ" * 60, " ", "<script>alert('chất riêng')</script>", "Mỗi ý tưởng đều xứng đáng có một khởi đầu đầy chất riêng của bạn"):
            page.locator("#campaign-line").fill(value[:60])
            check_layout(page)
        page.locator("#campaign-line").fill("")
        expect(page.locator("canvas")).to_have_attribute("aria-label", "Poster minh hoạ: Chuyện hay bắt đầu từ bạn. Phong cách gần gũi. Có dấu ấn Đúng chất.")
        page.locator("[data-workshop-shuffle]").click()
        assert page.locator("#campaign-line").input_value()
        page.locator('input[value="connect"]').focus()
        page.keyboard.press("ArrowRight")
        expect(workshop).to_have_attribute("data-mood", "bold")
        page.locator('input[name="campaign_stamp"]').focus()
        page.keyboard.press("Space")
        assert not page.locator('input[name="campaign_stamp"]').is_checked()
        assert "Có dấu ấn" not in page.locator("canvas").get_attribute("aria-label")
        page.locator("[data-workshop-shuffle]").click()
        with page.expect_download() as exported:
            page.locator("[data-workshop-download]").click()
        download = exported.value
        assert download.suggested_filename == "koc-ai-y-tuong-bold.png"
        target = OUTPUT / download.suggested_filename
        download.save_as(target)
        contents = target.read_bytes()
        assert contents[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", contents[16:24]) == (1080, 1080)
        assert len(contents) > 20000
        page.locator("[data-workshop-reset]").click()
        expect(workshop).to_have_attribute("data-mood", "connect")
        reset_difference = page.evaluate("""async original => {
            const image = new Image(); image.src = original; await image.decode();
            const comparison = document.createElement('canvas'); comparison.width = comparison.height = 1080;
            const context = comparison.getContext('2d'); context.drawImage(image, 0, 0);
            const old = context.getImageData(0, 0, 1080, 1080).data;
            const current = document.querySelector('canvas').getContext('2d').getImageData(0, 0, 1080, 1080).data;
            let delta = 0;
            for (let i = 0; i < old.length; i++) delta += Math.abs(old[i] - current[i]);
            return delta / old.length;
        }""", initial)
        # Canvas may switch GPU/software rasterization after repeated pixel reads.
        assert reset_difference < 0.5, f"Reset does not restore the poster: {reset_difference}"
        assert page.locator('input[name="campaign_stamp"]').is_checked()
        # New anchor must not trap the visitor outside the existing story.
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        page.wait_for_timeout(700)
        expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", "0")
        expect(page.locator(".hero-workshop-link")).to_be_in_viewport()
        context.close()

        for name, options in (("reduced-motion", {"reduced_motion": "reduce"}), ("no-javascript", {"java_script_enabled": False}), ("library-unavailable", {}), ("canvas-unavailable", {})):
            context = browser.new_context(viewport={"width": 390, "height": 844}, **options)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            if name == "library-unavailable":
                page.route("**/vendor/gsap.min.js*", lambda route: route.abort())
            if name == "canvas-unavailable":
                page.add_init_script("HTMLCanvasElement.prototype.getContext = () => null")
            page.goto(BASE)
            if name in ("no-javascript", "canvas-unavailable"):
                expect(page.locator(".workshop-fallback")).to_be_visible()
                expect(page.locator("[data-workshop-download]")).to_be_disabled()
                expect(page.locator("canvas")).to_be_hidden()
            else:
                expect(page.locator("[data-workshop]")).to_have_attribute("data-state", "ready")
                page.locator('input[value="different"]').check()
                check_layout(page)
            page.locator("[data-workshop]").screenshot(path=str(OUTPUT / f"{name}.png"))
            screenshots += 1
            context.close()
        assert not errors, errors
        assert not writes, writes
        browser.close()
    print(json.dumps({"home_workshop": "passed", "screenshots": screenshots, "png_export": "1080x1080",
                      "keyboard": True, "canvas_pixel_check": True, "fallbacks": True, "real_database_changes": 0}))


if __name__ == "__main__":
    main()
