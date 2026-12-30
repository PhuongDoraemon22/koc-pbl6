"""Browser checks for homepage motion. Only reads public pages; no database writes."""

import json

from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT


BASE = "http://127.0.0.1:8000"
OUTPUT = ROOT / "test-results" / "home-story"
CHAPTER_TIMES = (0, 1.85, 3.45, 5.05)


def check_layout(page):
    page.evaluate("""async () => {
        await Promise.all([...document.images].map(image => { image.loading = 'eager'; return image.decode(); }));
    }""")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "Horizontal overflow"
    assert page.evaluate("[...document.images].every(image => image.complete && image.naturalWidth)"), "Missing image"
    nav = page.locator(".home-header").bounding_box()
    assert abs(nav["y"]) <= 1, "Account navigation is not visible"
    for line in page.locator(".hero-title-line").all():
        assert line.evaluate("element => element.scrollWidth <= element.clientWidth + 1"), f"Campaign headline overflows at {page.viewport_size}"


def go_to_scene(page, scene):
    page.evaluate("""time => {
        const trigger = ScrollTrigger.getById('home-story');
        window.scrollTo({top: trigger.start + time / 5.3 * (trigger.end - trigger.start), behavior: 'instant'});
    }""", CHAPTER_TIMES[scene])
    expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", str(scene))
    page.wait_for_timeout(700)


def assert_clear_heading(page, index):
    selector = (".marketing-headline", "#match-title", "#team-title", ".finale-copy")[index]
    heading = page.locator(selector).bounding_box()
    assert heading["y"] >= 76 and heading["y"] + heading["height"] <= page.viewport_size["height"], "Clipped story heading"
    if index == 0:
        workshop_link = page.locator(".hero-workshop-link").bounding_box()
        cue = page.locator(".hero-scroll-cue").bounding_box()
        assert workshop_link["y"] + workshop_link["height"] <= cue["y"], "Hero calls to action overlap"
        stamp = page.locator(".hero-stamp").bounding_box()
        for portrait in page.locator("[data-story-portrait] .ldp").all():
            bounds = portrait.bounding_box()
            overlap_x = min(stamp["x"] + stamp["width"], bounds["x"] + bounds["width"]) - max(stamp["x"], bounds["x"])
            overlap_y = min(stamp["y"] + stamp["height"], bounds["y"] + bounds["height"]) - max(stamp["y"], bounds["y"])
            assert overlap_x <= 0 or overlap_y <= 0, "Portrait obscures the creative workshop stamp"
    for portrait in page.locator("[data-story-portrait] .ldp").all():
        bounds = portrait.bounding_box()
        overlap_x = min(heading["x"] + heading["width"], bounds["x"] + bounds["width"]) - max(heading["x"], bounds["x"])
        overlap_y = min(heading["y"] + heading["height"], bounds["y"] + bounds["height"]) - max(heading["y"], bounds["y"])
        assert overlap_x <= 0 or overlap_y <= 0, f"Portrait overlaps scene {index} heading at {page.viewport_size}"
    if index == 1 and page.locator(".selection-caption").evaluate("element => getComputedStyle(element).visibility === 'visible' && Number(getComputedStyle(element).opacity) > .1"):
        caption = page.locator(".selection-caption").bounding_box()
        for portrait in page.locator("[data-story-portrait] .ldp").all():
            bounds = portrait.bounding_box()
            assert caption["y"] + caption["height"] <= bounds["y"], "Moving portrait obscures selection caption"


def check_linear(page):
    assert not page.locator(".home-story.is-pinned").count()
    for scene in page.locator("[data-story-scene]").all():
        assert scene.get_attribute("aria-hidden") != "true"
        assert scene.evaluate("element => !element.inert && Number(getComputedStyle(element).opacity) > .99")
    assert page.locator(".story-finale").evaluate("""element =>
        Number(getComputedStyle(element.querySelector('.finale-backdrop')).zIndex) >
        Number(getComputedStyle(element, '::before').zIndex)
    """), "Linear scene background covers the finale artwork"
    check_record_composition(page)


def check_record_composition(page):
    disc = page.locator(".vinyl-disc")
    assert disc.evaluate("element => Math.abs(element.clientWidth - element.clientHeight) <= 1"), "Vinyl is not circular"
    assert disc.evaluate("element => getComputedStyle(element).borderRadius === '50%'"), "Vinyl loses its round edge"
    assert page.locator(".vinyl-grooves > span").count() == 11
    record = page.locator(".finale-record").bounding_box()
    copy = page.locator(".finale-copy").bounding_box()
    if page.viewport_size["width"] <= 600:
        assert record["y"] + record["height"] <= copy["y"], "Mobile vinyl overlaps the call to action"
    else:
        assert record["x"] >= copy["x"] + copy["width"], "Vinyl overlaps the call to action"
    sleeve = page.locator(".record-sleeve").bounding_box()
    disc_bounds = disc.bounding_box()
    assert sleeve["x"] < disc_bounds["x"] + disc_bounds["width"] and sleeve["x"] + sleeve["width"] > disc_bounds["x"], "Record is detached from its sleeve"
    assert sleeve["y"] < disc_bounds["y"] + disc_bounds["height"] and sleeve["y"] + sleeve["height"] > disc_bounds["y"], "Sleeve does not frame the record"
    if page.viewport_size["width"] > 600:
        assert sleeve["x"] >= copy["x"] + copy["width"], "Rotated sleeve obscures the call to action"
    for selector in (".sleeve-topline", ".sleeve-title", ".sleeve-edition"):
        assert page.locator(selector).evaluate("element => element.scrollWidth <= element.clientWidth + 1 && element.offsetLeft + element.offsetWidth <= element.parentElement.clientWidth + 1"), f"Album print exceeds the sleeve: {selector}"
    caption = page.locator(".record-caption")
    assert caption.evaluate("element => element.scrollWidth <= element.clientWidth + 1"), "Record caption overflows"
    caption_bounds = caption.bounding_box()
    assert caption_bounds["y"] >= max(sleeve["y"] + sleeve["height"], disc_bounds["y"] + disc_bounds["height"]), "Album obscures the caption"
    assert page.locator("audio, video[autoplay]").count() == 0, "Decorative record starts unwanted media"


def check_scene_composition(page, index):
    if index == 1:
        ticket = page.locator(".brief-paper")
        assert ticket.evaluate("element => element.scrollHeight <= element.clientHeight + 1"), "Brief ticket overflows"
        heading = page.locator(".story-match .story-scene-heading").bounding_box()
        brief = ticket.bounding_box()
        selection = page.locator(".selection-paper").bounding_box()
        assert brief["y"] >= heading["y"] + heading["height"], "Brief obscures its introduction"
        assert selection["x"] >= heading["x"] + heading["width"], "Casting collage obscures its introduction"
        criteria = page.locator(".selection-reasons").bounding_box()
        for portrait in page.locator("[data-story-portrait] .ldp").all():
            bounds = portrait.bounding_box()
            assert bounds["y"] + bounds["height"] <= criteria["y"], "Portrait covers the casting criteria"
    elif index == 2:
        paper = page.locator(".campaign-paper").bounding_box()
        heading = page.locator(".story-team .story-scene-heading").bounding_box()
        for card in page.locator(".team-paper").all():
            bounds = card.bounding_box()
            assert bounds["y"] >= heading["y"] + heading["height"], "Role obscures team introduction"
            overlap_x = min(paper["x"] + paper["width"], bounds["x"] + bounds["width"]) - max(paper["x"], bounds["x"])
            assert overlap_x <= 0, "Role covers the shared moodboard"
        for portrait in page.locator("[data-story-portrait] .ldp").all():
            bounds = portrait.bounding_box()
            assert bounds["x"] >= paper["x"] and bounds["x"] + bounds["width"] <= paper["x"] + paper["width"], "Team portrait leaves the shared moodboard"
            caption = page.locator(".campaign-caption").bounding_box()
            assert bounds["y"] + bounds["height"] <= caption["y"], "Team portrait obscures the campaign caption"
    elif index == 3:
        for portrait in page.locator("[data-story-portrait] .ldp").all():
            assert portrait.evaluate("element => Number(getComputedStyle(element.parentElement).opacity) < .01"), "Casting portrait obscures the vinyl"
        check_record_composition(page)
        heading = page.locator("#finale-title")
        assert heading.evaluate("element => element.scrollWidth <= element.clientWidth + 12"), "Finale title overflows its paper"


def check_photo_spread(page):
    paper = page.locator(".campaign-photo-spread").bounding_box()
    note = page.locator(".spread-handwritten").bounding_box()
    photo = page.locator(".spread-moodboard").bounding_box()
    assert note["y"] >= photo["y"] + photo["height"], "Photo covers the final collage caption"
    for selector in (".spread-production > figcaption", ".spread-moodboard > figcaption", ".spread-note", ".spread-handwritten"):
        text = page.locator(selector).bounding_box()
        assert text["y"] >= paper["y"] and text["y"] + text["height"] <= paper["y"] + paper["height"] + 1, f"Clipped collage caption: {selector}"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    errors = []
    screenshots = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        for width, height in ((1440, 900), (1920, 1080), (1280, 800), (1366, 768), (1024, 768)):
            page.set_viewport_size({"width": width, "height": height})
            page.goto(BASE)
            page.wait_for_function("document.querySelector('[data-scroll-story]').dataset.storyMode === 'pinned'")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(200)
            go_to_scene(page, 0)
            # Pointer depth is independent from the scroll transforms on the portraits.
            before = page.locator("[data-story-portrait] .ldp").first.bounding_box()["x"]
            page.mouse.move(width * 0.85, height * 0.45)
            page.wait_for_timeout(650)
            after = page.locator("[data-story-portrait] .ldp").first.bounding_box()["x"]
            assert abs(after - before) > 2, "Campaign portraits do not respond to the pointer"
            assert_clear_heading(page, 0)
            page.mouse.move(5, 5)
            page.wait_for_timeout(650)
            page.locator("[data-hero-next]").click()
            expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", "1")
            positions = []
            for index in range(4):
                go_to_scene(page, index)
                page.screenshot(path=str(OUTPUT / f"scene-{index + 1}-{width}.png"))
                screenshots += 1
                check_layout(page)
                assert_clear_heading(page, index)
                check_scene_composition(page, index)
                for current, scene in enumerate(page.locator("[data-story-scene]").all()):
                    assert scene.evaluate("element => element.inert") == (current != index), f"Wrong focus state in scene {index}: {current}"
                positions.append(page.locator("[data-story-portrait]").first.bounding_box()["x"])
            assert max(positions) - min(positions) > 150, "The same portraits did not move between scenes"
            for time in (1.15, 2.75, 4.4, 4.85):
                page.evaluate("""time => {
                    const trigger = ScrollTrigger.getById('home-story');
                    window.scrollTo({top: trigger.start + time / 5.3 * (trigger.end - trigger.start), behavior: 'instant'});
                }""", time)
                page.wait_for_timeout(700)
                check_layout(page)
                if time == 4.4:
                    assert page.locator(".story-finale").evaluate("element => Number(getComputedStyle(element).opacity) > .1"), "Scene becomes blank before the record arrives"
                if time == 4.85:
                    assert page.locator(".vinyl-disc").evaluate("element => Math.abs(new DOMMatrix(getComputedStyle(element).transform).b) > .05"), "Vinyl does not turn with the scene transition"
                page.screenshot(path=str(OUTPUT / f"transition-{time}-{width}.png"))
                screenshots += 1
            page.locator('[data-story-go="1"]').focus()
            page.keyboard.press("Enter")
            expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", "1")
            page.locator('[data-story-go="2"]').click()
            expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", "2")
            page.locator("[data-story-next]").click()
            expect(page.locator("[data-scroll-story]")).to_have_attribute("data-active-scene", "3")
            page.locator(".finale-details").click()
            expect(page.locator("#solution-title")).to_be_in_viewport()
            check_layout(page)
            go_to_scene(page, 0)
            before = page.evaluate("scrollY")
            page.mouse.wheel(0, 500)
            page.wait_for_timeout(800)
            assert page.evaluate("scrollY") > before + 300, "Native wheel scrolling was intercepted"

        # Reuse the pinned page to catch unreverted transforms and stale inert states.
        for width, height in ((390, 844), (320, 740), (768, 1024)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(350)
            check_linear(page)
            page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
            for index, scene in enumerate(page.locator("[data-story-scene]").all()):
                scene.scroll_into_view_if_needed()
                page.wait_for_timeout(750)
                check_layout(page)
                page.screenshot(path=str(OUTPUT / f"linear-{index + 1}-{width}.png"))
                screenshots += 1
            page.locator('[data-story-go="3"]').click()
            expect(page.locator("#finale-title")).to_be_in_viewport()
            page.locator(".campaign-photo-spread").scroll_into_view_if_needed()
            check_layout(page)
            check_photo_spread(page)
            page.locator(".campaign-photo-spread").screenshot(path=str(OUTPUT / f"photo-spread-{width}.png"))
            screenshots += 1
        page.set_viewport_size({"width": 1440, "height": 900})
        page.wait_for_function("document.querySelector('[data-scroll-story]').dataset.storyMode === 'pinned'")
        go_to_scene(page, 1)
        check_layout(page)
        context.close()

        for name, options in (
            ("reduced-motion", {"reduced_motion": "reduce"}),
            ("no-javascript", {"java_script_enabled": False}),
            ("library-unavailable", {}),
            ("low-height", {"viewport": {"width": 1440, "height": 720}}),
        ):
            fallback = browser.new_context(**{"viewport": {"width": 1440, "height": 900}, **options})
            fallback_page = fallback.new_page()
            fallback_page.on("pageerror", lambda error: errors.append(str(error)))
            if name == "library-unavailable":
                fallback_page.route("**/vendor/gsap.min.js*", lambda route: route.abort())
            fallback_page.goto(BASE)
            fallback_page.wait_for_timeout(300)
            check_linear(fallback_page)
            if name == "low-height":
                fallback_page.wait_for_timeout(650)
                expect(fallback_page.locator(".hero-scroll-cue")).to_be_in_viewport()
                check_layout(fallback_page)
                fallback_page.screenshot(path=str(OUTPUT / "hero-low-height.png"))
                screenshots += 1
            fallback_page.locator("#bat-dau").scroll_into_view_if_needed()
            check_layout(fallback_page)
            expect(fallback_page.locator("#finale-title")).to_be_in_viewport()
            fallback_page.screenshot(path=str(OUTPUT / f"{name}.png"))
            screenshots += 1
            if name == "low-height":
                assert fallback_page.locator(".campaign-features .feature-card").count() == 6
                for selector, filename in ((".campaign-solutions", "solutions-1440"), (".campaign-signoff", "signoff-1440")):
                    fallback_page.locator(selector).screenshot(path=str(OUTPUT / f"{filename}.png"))
                    check_layout(fallback_page)
                    screenshots += 1
                check_photo_spread(fallback_page)
            fallback.close()
        assert not errors, errors
        browser.close()
    print(json.dumps({"home_story": "passed", "screenshots": screenshots, "reduced_motion": True,
                      "no_javascript": True, "library_failure_fallback": True, "real_database_changes": 0}))


if __name__ == "__main__":
    main()
