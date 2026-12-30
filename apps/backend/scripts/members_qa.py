"""Isolated UI fixtures only: no real Supabase writes and no outgoing email."""
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from apps.backend.app.core.config import ROOT, Settings
from apps.backend.app.core.errors import AppError
from apps.backend.app.main import create_app
from apps.backend.app.modules.members.service import MembersService
from apps.backend.app.services.invitation_email import invitation_link
from apps.backend.scripts.browser_qa import BrowserDashboard, assert_no_overflow, screenshot
from apps.backend.tests.test_auth import PROFILE, FakeAuth, session


class ActivationAuth(FakeAuth):
    def activate(self, data):
        self.activated = data
        return type("Result", (), {"session": session()})()


class BrowserMembers:
    def __init__(self, settings, profile):
        self.settings = settings
        self.members = [{**profile, "status": "active", "created_at": "2026-10-01T00:00:00Z"}]
        self.invitations = []
        self.fail = False
        self.delivery = "manual"
        self.calls = 0

    def list(self, identity, query):
        MembersService.authorize(identity)
        if self.fail:
            raise AppError("Database cần cập nhật: 004_member_invitations.sql", 503)
        items = self.members if query.view == "members" else self.invitations
        items = [row for row in items if (not query.role or row["role"] == query.role)
                 and (not query.status or row["status"] == query.status)
                 and query.search.lower() in (row["email"] + " " + (row.get("full_name") or "")).lower()]
        page = min(query.page, max(1, (len(items) + 9) // 10))
        return {"items": items[(page - 1) * 10:page * 10], "total": len(items), "page": page,
                "page_size": 10, "delivery_mode": "manual", "counts": {"members": len(self.members), "invitations": len(self.invitations)}}

    def create(self, identity, data):
        MembersService.authorize(identity)
        self.calls += 1
        if any(row["email"] == data.email and row["status"] == "pending" for row in self.invitations):
            raise AppError("Email này đã có lời mời.", 409)
        row = {**data.model_dump(), "id": str(uuid4()), "invite_code": uuid4().hex.upper(),
               "status": "pending", "delivery_status": self.delivery,
               "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()}
        row["activation_url"] = invitation_link(self.settings, row)
        self.invitations.insert(0, row)
        return {"invitation": row, "message": "Lời mời đã được lưu nhưng gửi email thất bại." if self.delivery == "failed" else "Đã tạo lời mời. Email chưa được gửi."}

    def resend(self, identity, invitation_id):
        MembersService.authorize(identity)
        row = next(row for row in self.invitations if row["id"] == invitation_id)
        row["invite_code"] = uuid4().hex.upper()
        row["activation_url"] = invitation_link(self.settings, row)
        return {"invitation": row, "message": "Đã cấp lại lời mời. Email chưa được gửi."}

    def revoke(self, identity, invitation_id):
        MembersService.authorize(identity)
        row = next(row for row in self.invitations if row["id"] == invitation_id)
        row.update(status="revoked", activation_url=None, invite_code=None)
        return {"invitation": row, "message": "Đã thu hồi lời mời."}


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    app = create_app(Settings(public_url=base, session_secret="isolated-members-browser-test"))
    auth = ActivationAuth()
    auth.profile.update(role="business_admin", company_id=str(uuid4()))
    members = BrowserMembers(app.state.settings, auth.profile)
    app.state.auth, app.state.members, app.state.dashboard = auth, members, BrowserDashboard()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(.05)
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/auth/login")
            page.locator('#email').fill(PROFILE["email"])
            page.locator('#password').fill('Valid@123')
            page.get_by_role('button', name='Đăng nhập', exact=True).click()
            page.wait_for_url(base + '/app')
            page.locator('[data-view="members"]').click()
            expect(page.locator('.people-table')).to_be_visible()
            expect(page.get_by_role('tab', name='Thành viên')).to_have_attribute('aria-selected', 'true')
            for width in (1920, 1440, 1024, 768, 390, 320):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(350)
                assert_no_overflow(page)
                screenshot(page, output / f'members-{width}.png')
                page.locator('[data-people-action="invite"]').first.click()
                expect(page.locator('#people-invite-dialog')).to_be_visible()
                assert page.locator('#invite-role option').count() == 2
                page.locator('#people-invite-form [type="submit"]').click()
                expect(page.locator('#people-invite-error')).to_contain_text('nhập email')
                assert_no_overflow(page)
                screenshot(page, output / f'member-invite-{width}.png')
                page.keyboard.press('Escape')
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.get_by_role('tab', name='Lời mời').click()
            expect(page.locator('.people-empty b')).to_have_text('Chưa có lời mời')
            page.locator('[data-people-action="invite"]').first.click()
            page.locator('#invite-email').fill('member@example.org')
            page.locator('#invite-name').fill('<img src=x onerror=alert(1)>')
            page.locator('#invite-role').select_option('marketing_manager')
            page.locator('#people-invite-form [type="submit"]').click()
            expect(page.locator('#people-share-dialog')).to_be_visible()
            expect(page.locator('#people-share-content')).to_contain_text('Email chưa được gửi')
            assert page.locator('#people-share-content img').count() == 0
            old_code = page.locator('#people-share-code').input_value()
            link = page.locator('#people-share-url').input_value()
            assert '#email=' in link and '?' not in link
            page.evaluate("Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async () => {throw Error('denied')}}})")
            page.locator('[data-people-action="copy-url"]').click()
            expect(page.locator('#people-copy-feedback')).to_contain_text('chưa cho phép')
            screenshot(page, output / 'member-share-desktop.png')
            page.set_viewport_size({"width": 320, "height": 740})
            page.wait_for_timeout(350)
            screenshot(page, output / 'member-share-mobile.png')
            assert_no_overflow(page)
            page.keyboard.press('Escape')
            page.locator('[data-people-action="resend"]').first.click()
            expect(page.locator('#people-confirm-message')).to_contain_text('mã cũ sẽ mất hiệu lực')
            page.locator('[data-people-action="confirm"]').click()
            expect(page.locator('#people-share-dialog')).to_be_visible()
            assert page.locator('#people-share-code').input_value() != old_code
            page.keyboard.press('Escape')
            page.locator('[data-people-action="revoke"]').first.click()
            page.locator('[data-people-action="confirm"]').click()
            expect(page.locator('.people-table')).to_contain_text('Đã thu hồi')
            assert page.locator('[data-people-action="share"]').count() == 0
            members.delivery = 'failed'
            for index in range(12):
                members.create({"profile": auth.profile}, type('Data', (), {"model_dump": lambda self, i=index: {"email": f'qa{i}@example.org', "full_name": f'QA {i}', "role": 'marketing'}, "email": f'qa{index}@example.org'})())
            page.locator('[data-people-action="refresh"]').first.click()
            expect(page.locator('[data-people-total]')).to_contain_text('/ 13 lời mời')
            page.locator('[data-people-action="next"]').click()
            expect(page.locator('[data-people-page]')).to_have_text('Trang 2 / 2')
            page.locator('[name="people-search"]').fill('qa11@')
            expect(page.locator('[data-people-total]')).to_contain_text('/ 1 lời mời')
            page.locator('[name="people-role"]').select_option('marketing_manager')
            expect(page.locator('.people-empty b')).to_have_text('Không có kết quả phù hợp')
            page.get_by_role('tab', name='Thành viên').click()
            page.get_by_role('tab', name='Thành viên').press('ArrowRight')
            expect(page.get_by_role('tab', name='Lời mời')).to_be_focused()
            expect(page.locator('.people-table')).to_contain_text('Gửi email thất bại')
            for width in (1440, 390, 320):
                page.set_viewport_size({"width": width, "height": 900})
                page.wait_for_timeout(350)
                assert_no_overflow(page)
                screenshot(page, output / f'member-invitations-{width}.png')
            members.fail = True
            page.locator('[data-people-action="refresh"]').first.click()
            expect(page.locator('.people-results')).to_contain_text('004_member_invitations.sql')
            members.fail = False
            page.get_by_role('button', name='Thử lại', exact=True).click()
            expect(page.locator('.people-table')).to_be_visible()
            for theme in ('dark', 'forest'):
                page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
                screenshot(page, output / f'members-theme-{theme}.png')
            activation = context.new_page()
            activation.on('pageerror', lambda error: errors.append(str(error)))
            activation.goto(link)
            expect(activation.locator('#email')).to_have_value('member@example.org')
            expect(activation.locator('#invite_code')).to_have_value(old_code)
            assert not activation.evaluate('location.hash')
            activation.locator('#has_account').check()
            expect(activation.locator('#activation-confirm')).to_be_hidden()
            activation.locator('#full_name').fill('Test Member')
            activation.locator('#password').fill('Valid@123')
            for width in (1440, 390, 320):
                activation.set_viewport_size({"width": width, "height": 900})
                assert_no_overflow(activation)
                screenshot(activation, output / f'activation-member-{width}.png')
            activation.get_by_role('button', name='Kích hoạt', exact=True).click()
            activation.wait_for_url(base + '/app')
            assert auth.activated.email == 'member@example.org'
            browser.close()
        assert not errors, errors
        print('Members browser QA passed: responsive tables/dialogs, invitations, filters, pagination, errors, keyboard and activation. No real DB writes or emails.')
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == '__main__':
    main()
