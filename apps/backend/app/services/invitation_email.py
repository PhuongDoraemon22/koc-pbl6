import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from urllib.parse import urlencode

from ..core.config import Settings


def invitation_link(settings: Settings, invitation: dict) -> str:
    # Fragments do not reach access logs or the Referer header.
    fragment = urlencode({"email": invitation["email"], "code": invitation["invite_code"],
                          "name": invitation.get("full_name") or ""})
    return f"{settings.public_url}/auth/activate#{fragment}"


class InvitationEmail:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def mode(self):
        return self.settings.invitation_email_mode

    def send(self, invitation: dict, company_name: str):
        settings = self.settings
        if (self.mode != "smtp" or not settings.smtp_host or not settings.smtp_from
                or settings.smtp_security not in {"starttls", "ssl"}):
            raise ValueError("Invitation SMTP is not configured")
        message = EmailMessage()
        message["Subject"] = "KOC.AI - Lời mời tham gia doanh nghiệp"
        message["From"] = settings.smtp_from
        message["To"] = invitation["email"]
        message["Date"] = formatdate(localtime=False)
        message["Message-ID"] = make_msgid()
        role = {"marketing": "Marketing", "marketing_manager": "Quản lý Marketing"}[invitation["role"]]
        expires = datetime.fromisoformat(invitation["expires_at"].replace("Z", "+00:00"))
        expires = expires.astimezone(timezone(timedelta(hours=7))).strftime("%H:%M %d/%m/%Y")
        message.set_content(
            f"Xin chào {invitation.get('full_name') or invitation['email']},\n\n"
            f"Bạn được mời tham gia {company_name} trên KOC.AI với vai trò {role}.\n\n"
            f"Liên kết kích hoạt: {invitation_link(settings, invitation)}\n"
            f"Email được mời: {invitation['email']}\nMã mời: {invitation['invite_code']}\n"
            f"Hết hạn lúc {expires} (giờ Việt Nam).\n\n"
            "Nếu đã có tài khoản, hãy dùng mật khẩu hiện tại khi nhận lời mời. "
            "Không chia sẻ mã hoặc liên kết này với người khác.\n"
            "Nếu không mong đợi lời mời, bạn có thể bỏ qua email.\n"
        )
        context = ssl.create_default_context()
        options = {"host": settings.smtp_host, "port": settings.smtp_port, "timeout": 10}
        connection = (smtplib.SMTP_SSL(**options, context=context) if settings.smtp_security == "ssl"
                      else smtplib.SMTP(**options))
        with connection as smtp:
            if settings.smtp_security == "starttls":
                smtp.ehlo()
                smtp.starttls(context=context)
                smtp.ehlo()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            if smtp.send_message(message):
                raise smtplib.SMTPException("Invitation recipient refused")
