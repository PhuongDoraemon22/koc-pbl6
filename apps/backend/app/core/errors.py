class AppError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def supabase_error(error: Exception, migration: str | None = "003_auth_onboarding.sql") -> AppError:
    code = str(getattr(error, "code", ""))
    marker = str(getattr(error, "message", ""))
    business_errors = {
        "registration_email_not_verified": "Bạn cần xác minh email trước khi nộp hồ sơ.",
        "registration_account_not_eligible": "Tài khoản chưa đủ điều kiện nộp hồ sơ doanh nghiệp.",
        "registration_missing_documents": "Bạn chưa tải đủ giấy tờ bắt buộc.",
        "registration_missing_consents": "Cần đồng ý cả ba cam kết để gửi hồ sơ.",
        "registration_invalid_tax_code": "Mã số thuế chưa đúng định dạng.",
        "registration_review_forbidden": "Bạn không có quyền xét duyệt hồ sơ.",
        "registration_not_pending": "Hồ sơ này đã có kết quả xét duyệt. Hãy cập nhật danh sách.",
        "registration_checks_required": "Cần xác nhận đã đối chiếu MST và giấy tờ.",
        "registration_account_already_assigned": "Tài khoản đã thuộc một doanh nghiệp.",
        "registration_rejection_reason_required": "Vui lòng nhập lý do từ chối.",
        "invitation_invalid": "Lời mời không hợp lệ, đã hết hạn hoặc đã được sử dụng.",
        "invitation_company_inactive": "Doanh nghiệp của lời mời chưa hoạt động.",
        "invitation_email_mismatch": "Email không trùng với email được mời.",
        "invitation_account_already_assigned": "Tài khoản đã thuộc một doanh nghiệp.",
        "members_forbidden": "Bạn không có quyền quản lý nhân sự của doanh nghiệp này.",
        "members_invalid_filter": "Bộ lọc nhân sự chưa hợp lệ.",
        "invitation_not_found": "Không tìm thấy lời mời trong doanh nghiệp của bạn.",
        "invitation_duplicate": "Email này đã có lời mời. Hãy cấp lại hoặc thu hồi lời mời hiện có.",
        "invitation_existing_member": "Email này đã là thành viên của doanh nghiệp.",
        "invitation_account_unavailable": "Email này không đủ điều kiện nhận lời mời doanh nghiệp.",
        "invitation_closed": "Lời mời đã được nhận hoặc thu hồi. Hãy tải lại danh sách.",
        "invitation_role_forbidden": "Chỉ được mời vai trò Marketing hoặc Quản lý Marketing.",
        "invitation_invalid_email": "Thông tin người nhận lời mời chưa hợp lệ.",
        "invitation_invalid_action": "Thao tác với lời mời chưa hợp lệ.",
    }
    if marker in business_errors:
        status = 403 if marker in {"members_forbidden", "invitation_role_forbidden"} else 404 if marker == "invitation_not_found" else 409
        return AppError(business_errors[marker], status)
    schema_message = (f"Database cần cập nhật. Hãy chạy file {migration} trong Supabase SQL Editor."
                      if migration else "Chưa tải được dữ liệu do truy vấn không khớp cấu trúc database. Vui lòng báo lại nhóm phát triển.")
    messages = {
        "invalid_credentials": "Email hoặc mật khẩu chưa đúng.",
        "email_not_confirmed": "Bạn cần xác minh email trước khi đăng nhập.",
        "user_already_exists": "Email này đã được đăng ký. Hãy đăng nhập.",
        "email_exists": "Email này đã được đăng ký. Hãy đăng nhập.",
        "weak_password": "Mật khẩu chưa đủ mạnh. Hãy dùng ít nhất 8 ký tự, chữ hoa, chữ thường, số và ký tự đặc biệt.",
        "email_address_invalid": "Email không hợp lệ hoặc chưa được dịch vụ email cho phép.",
        "over_email_send_rate_limit": "Đã đạt giới hạn gửi email. Vui lòng thử lại sau.",
        "over_request_rate_limit": "Bạn thao tác quá nhanh. Vui lòng thử lại sau.",
        "otp_expired": "Mã xác minh không đúng hoặc đã hết hạn. Hãy gửi lại mã.",
        "signup_disabled": "Đăng ký tài khoản đang tạm đóng.",
        "23505": "Email hoặc mã số thuế này đã có hồ sơ đăng ký.",
        "PGRST202": schema_message,
        "PGRST204": schema_message,
        "42703": schema_message,
        "42P01": "Chưa có bảng dữ liệu. Hãy chạy schema Supabase của dự án.",
        "42501": "Database chưa cấp đủ quyền cho thao tác này. Hãy kiểm tra migration và API key.",
    }
    message = messages.get(code, "Chưa thể kết nối dịch vụ. Vui lòng thử lại sau.")
    if "rate_limit" in code:
        status = 429
    elif code == "invalid_credentials":
        status = 401
    elif code == "email_not_confirmed":
        status = 403
    elif code in {"23505", "user_already_exists", "email_exists"}:
        status = 409
    elif code in {"weak_password", "email_address_invalid", "otp_expired", "signup_disabled"}:
        status = 400
    else:
        status = 503
    return AppError(message, status)
