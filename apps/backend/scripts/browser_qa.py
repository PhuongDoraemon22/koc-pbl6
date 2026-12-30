import json
import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.main import create_app
from apps.backend.tests.test_auth import APP_ID, PROFILE, FakeAuth, FakeDashboard
from apps.backend.tests.studio_fixtures import FakeStudio


class BrowserDashboard(FakeDashboard):
    def __init__(self):
        self.application = None

    def snapshot(self, identity):
        profile = identity["profile"]
        role = profile["role"]
        if not profile.get("company_id") and role != "system_admin":
            return {"mode": "onboarding", "profile": profile, "application": self.application, "notifications": []}
        company = {"name": "QA Company", "legal_name": "QA Company", "email": "contact@example.org",
                   "tax_code": "0123456789", "phone": "0901234567", "address": "123 Test Street", "industry": "Công nghệ"}
        return {"mode": role, "profile": profile, "company": company, "companies": [], "applications": [],
                "stats": {"companies": 0, "users": 0, "pending": 0, "running": 0, "risks": 0},
                "members": [profile], "campaigns": [], "notifications": []}


def assert_no_overflow(page):
    page.evaluate("""async () => {
        await Promise.all([...document.images].map(image => { image.loading = 'eager'; return image.decode(); }));
    }""")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "Horizontal page overflow"
    assert page.evaluate("[...document.querySelectorAll('img')].every(image => image.complete && image.naturalWidth > 0)"), "Missing image"


def screenshot(page, path):
    page.evaluate("document.activeElement?.blur(); window.scrollTo({top: 0, behavior: 'instant'})")
    page.screenshot(path=str(path), full_page=True)


def main():
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(Settings(public_url=base, session_secret="browser-qa-only-secret"))
    auth = FakeAuth()
    dashboard = BrowserDashboard()
    app.state.auth = auth
    app.state.dashboard = dashboard
    app.state.studio = FakeStudio(auth.profile)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.05)
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            for width, height, size in ((1440, 900, "desktop"), (390, 844, "mobile")):
                page.set_viewport_size({"width": width, "height": height})
                for path, name in (("/", "home"), ("/auth/login", "login"), ("/auth/register", "register"), ("/auth/activate", "activate")):
                    page.goto(base + path)
                    page.wait_for_timeout(250)
                    assert_no_overflow(page)
                    screenshot(page, output / f"{name}-{size}.png")
                    if name == "home":
                        assert page.locator(".story-chapters").bounding_box()["y"] < height
                        assert page.locator("[data-story-scene]").count() == 4
                        assert page.evaluate("getComputedStyle(document.querySelector('.feature-card')).borderTopWidth === '3px'")
                    if name in ("login", "register"):
                        form = page.locator(".auth-container > .card").bounding_box()
                        assert abs(form["x"] + form["width"] / 2 - width / 2) < 2
                        assert page.evaluate("getComputedStyle(document.querySelector('.auth-container > .card')).borderTopWidth === '3px'")
                        if size == "desktop":
                            for portrait in page.locator(".auth-backdrop .ldp").all():
                                bounds = portrait.bounding_box()
                                assert bounds["x"] + bounds["width"] < form["x"] or bounds["x"] > form["x"] + form["width"]
                page.goto(base + "/auth/login")
                page.locator("button[type=submit]").click()
                expect(page.locator("#email")).to_have_attribute("aria-invalid", "true")
                expect(page.locator("#form-error")).to_contain_text("bắt buộc")
                page.locator("#email").fill(PROFILE["email"])
                page.locator("#password").fill("wrong")
                page.get_by_role("button", name="Đăng nhập", exact=True).click()
                page.locator("#form-error").wait_for(state="visible")
                assert "Email hoặc mật khẩu" in page.locator("#form-error").inner_text()
                page.locator("[data-password]").click()
                assert page.locator("#password").get_attribute("type") == "text"
                expect(page.locator("[data-password]")).to_have_attribute("aria-pressed", "true")
            for width, height in ((320, 740), (768, 1024), (1920, 1080)):
                page.set_viewport_size({"width": width, "height": height})
                for path, name in (("/", "home"), ("/auth/login", "login"), ("/auth/register", "register")):
                    page.goto(base + path)
                    assert_no_overflow(page)
                    screenshot(page, output / f"{name}-{width}.png")
                    if name == "home":
                        assert page.locator(".story-chapters").bounding_box()["y"] < height
                    if name == "register" and width == 320:
                        page.locator("#company_email").scroll_into_view_if_needed()
                        assert page.locator(".signup-intro").bounding_box()["y"] >= -1
                        for indicator in page.locator(".signup-steps li").all():
                            bounds = indicator.bounding_box()
                            assert bounds["x"] >= 0 and bounds["x"] + bounds["width"] <= width
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(base + "/auth/register")
            page.locator("#next-step").click()
            expect(page.locator("#company_name")).to_have_attribute("aria-invalid", "true")
            for name, value in {"company_name": "QA Company", "tax_code": "0123456789", "address": "123 Test Street",
                                "phone": "0901234567", "company_email": "contact@example.org"}.items():
                page.locator(f"[name={name}]").fill(value)
            page.locator("#next-step").click()
            page.locator('[data-step-link="0"]').click()
            expect(page.locator('[data-step="0"]')).to_be_visible()
            expect(page.locator("#company_name")).to_have_value("QA Company")
            page.locator("#next-step").click()
            for name, value in {"full_name": "Test Owner", "identity_number": "012345678901", "email": PROFILE["email"],
                                "password": "Valid@123", "confirm_password": "Valid@123"}.items():
                page.locator(f"[name={name}]").fill(value)
            expect(page.locator("#password-strength")).to_have_text("Mật khẩu mạnh")
            assert page.locator(".password-meter .passed").count() == 4
            page.locator('[data-password="confirm_password"]').click()
            expect(page.locator("#confirm_password")).to_have_attribute("type", "text")
            for width, height in ((320, 740), (390, 844), (768, 1024), (1440, 900)):
                page.set_viewport_size({"width": width, "height": height})
                assert_no_overflow(page)
                screenshot(page, output / f"register-representative-{width}.png")
            screenshot(page, output / "register-representative.png")
            page.locator("#next-step").click()
            page.locator("#next-step").click()
            expect(page.locator("#form-error")).to_contain_text("giấy tờ bắt buộc")
            page.locator('[name="dkkd"]').set_input_files({"name": "invalid.txt", "mimeType": "text/plain", "buffer": b"QA fixture"})
            expect(page.locator("#form-error")).to_contain_text("không vượt quá 5 MB")
            for name in ("dkkd", "cccd"):
                page.locator(f"[name={name}]").set_input_files({"name": name + ".pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7\nQA fixture"})
            page.locator('[data-remove-file="dkkd"]').click()
            expect(page.locator('[data-file-label="dkkd"]')).to_have_text("PDF, JPG, PNG · Tối đa 5 MB")
            expect(page.locator('[data-remove-file="dkkd"]')).to_be_hidden()
            page.locator('[name="dkkd"]').set_input_files({"name": "dkkd.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7\nQA fixture"})
            page.locator('[data-upload-zone="tm"]').evaluate("""zone => {
                const transfer = new DataTransfer();
                transfer.items.add(new File(['%PDF-1.7\\nQA fixture'], 'nhan-hieu.pdf', {type: 'application/pdf'}));
                zone.dispatchEvent(new DragEvent('drop', {bubbles: true, dataTransfer: transfer}));
            }""")
            expect(page.locator('[data-file-label="tm"]')).to_contain_text("nhan-hieu.pdf")
            page.locator('[data-remove-file="tm"]').click()
            for width, height in ((320, 740), (390, 844), (768, 1024), (1440, 900)):
                page.set_viewport_size({"width": width, "height": height})
                assert_no_overflow(page)
                screenshot(page, output / f"register-documents-{width}.png")
                if width <= 390:
                    assert page.locator(".document-details").first.bounding_box()["width"] >= 150
            screenshot(page, output / "register-documents.png")
            page.locator("#next-step").click()
            page.locator("[data-open-policy]").click()
            expect(page.locator("#policy-dialog")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator("#policy-dialog")).to_be_hidden()
            page.locator("#send-code").click()
            page.wait_for_function("document.querySelector('#send-code').textContent === 'Gửi lại mã'")
            page.locator("#verification-token").fill("12345678")
            for name in ("agree_truth", "agree_terms", "agree_verification"):
                page.locator(f"[name={name}]").check()
            for width, height in ((320, 740), (390, 844), (768, 1024), (1440, 900)):
                page.set_viewport_size({"width": width, "height": height})
                assert_no_overflow(page)
                screenshot(page, output / f"register-verification-{width}.png")
            screenshot(page, output / "register-verification.png")
            page.locator("#next-step").click()
            page.wait_for_url(base + "/app")
            assert auth.submitted is not None
            page.get_by_role("heading", name="Hoàn tất đăng ký doanh nghiệp").wait_for()
            dashboard.application = {"id": APP_ID, "company_name": "QA Company", "email": "contact@example.org",
                                     "tax_code": "0123456789", "status": "pending_review", "created_at": "2026-10-14T01:00:00Z"}
            page.reload()
            page.get_by_role("heading", name="QA Company").wait_for()
            page.screenshot(path=str(output / "workspace-pending.png"), full_page=True)
            auth.profile.update(role="business_admin", company_id=APP_ID)
            page.get_by_role("button", name="Cập nhật trạng thái").click()
            page.wait_for_function("document.querySelector('.app').dataset.role === 'business_admin'")
            page.get_by_role("button", name="Nhân sự", exact=True).wait_for()
            for role in ("marketing", "marketing_manager", "business_admin", "system_admin"):
                auth.profile.update(role=role, company_id=None if role == "system_admin" else APP_ID)
                for width, height, size in ((1440, 900, "desktop"), (390, 844, "mobile")):
                    page.set_viewport_size({"width": width, "height": height})
                    page.goto(base + "/app")
                    page.locator(".studio-page-heading" if role == "marketing" else "#workspace-content .top").wait_for()
                    assert_no_overflow(page)
                    page.screenshot(path=str(output / f"workspace-{role}-{size}.png"), full_page=True)
                    if role == "marketing":
                        page.goto(base + "/app#/notifications")
                        page.locator('.studio-mail').wait_for()
                        continue
                    if size == "mobile":
                        page.locator("#menu-toggle").click()
                    page.locator('[data-view="notifications"]').click()
                    page.get_by_text("Chưa có thông báo.", exact=True).wait_for()
            if page.viewport_size["width"] < 860:
                page.locator("#menu-toggle").click()
            page.locator("#logout").click()
            page.wait_for_url(base + "/auth/login")
            assert auth.revoked
            assert not errors, errors
            browser.close()
        print(json.dumps({"browser_checks": "passed", "screenshots": len(list(output.glob("*.png"))),
                          "viewports": ["320x740", "390x844", "768x1024", "1440x900", "1920x1080"], "real_database_changes": 0}))
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == "__main__":
    main()
