# Chạy đăng ký, đăng nhập và trang chủ

Web dùng FastAPI + Jinja2, cùng một server cho giao diện và API. Giao diện theo prototype, bằng tiếng Việt. Các số liệu trong không gian làm việc lấy từ database; không cần chạy seed demo.

## 1. Cập nhật database

Nếu đã chạy `001_init_schema.sql`, chạy thêm `database/supabase/003_auth_onboarding.sql` rồi `database/supabase/004_member_invitations.sql` trong Supabase SQL Editor. Nếu đã chạy `003`, chỉ cần chạy thêm `004`. Dự án mới chạy `001` → `003` → `004`. Dữ liệu mẫu nghiệp vụ dùng [file `005`](BUSINESS_DEMO_DATA.md) sau khi có tài khoản demo. Không dùng file `002` nếu cần giữ kho KOC/AI là dữ liệu thật.

Migration bổ sung người nộp hồ sơ, kho giấy tờ riêng, các hàm giao dịch để nộp/xét duyệt hồ sơ và nhận lời mời. Khi Admin duyệt, database tạo doanh nghiệp và cấp vai trò Quản trị doanh nghiệp trong cùng một giao dịch. Mọi tài khoản tự đăng ký ban đầu chưa thuộc doanh nghiệp; thông tin role/company trong metadata công khai không được dùng để cấp quyền.

## 2. Cấu hình `.env`

Giữ URL và key của project đã kết nối. Backend hỗ trợ cả tên mới lẫn tên legacy:

| Biến mới | Tên legacy tương ứng | Mục đích |
| --- | --- | --- |
| `SUPABASE_URL` | Như nhau | URL project |
| `SUPABASE_PUBLISHABLE_KEY` | `SUPABASE_ANON_KEY` | Supabase Auth và truy vấn theo phiên người dùng |
| `SUPABASE_SECRET_KEY` | `SUPABASE_SERVICE_ROLE_KEY` | Thao tác đặc quyền tại backend |

Nếu dùng tên mới thì bỏ các biến legacy đang chứa placeholder. Các key không được gửi vào HTML/JavaScript. `DATABASE_URL` không bắt buộc cho phiên bản này vì backend sử dụng Supabase SDK/Data API.

Các cấu hình bổ sung có mặc định phù hợp chạy local:

```dotenv
PUBLIC_URL=http://127.0.0.1:8000
COOKIE_SECURE=false
SUPABASE_DOCUMENT_BUCKET=company-verification
APP_SECRET_KEY=
```

Để trống `APP_SECRET_KEY` thì ứng dụng tạo khoá riêng trong `.local/session.key`. Giữ khoá này để các phiên local còn hợp lệ sau khi khởi động lại. Khi triển khai nhiều instance, đặt cùng một secret ngẫu nhiên dài trong môi trường backend và dùng `COOKIE_SECURE=true` với HTTPS.

## 3. Xác minh email bằng mã thật

Trong Supabase Dashboard, bật Email/Password và Confirm email trong phần cấu hình Supabase Auth. Mở trang Email Templates, chọn **Confirm sign up**:

- Subject: `Mã xác minh tài khoản KOC.AI`.
- Body: nội dung file `database/supabase/email_signup.html`.

Template dùng `{{ .Token }}` để gửi mã OTP thay cho liên kết. Người dùng nhập mã tại bước 4; backend kiểm tra bằng Supabase Auth. Mã không được tự sinh hay hardcode trong web. Xem [Email Templates](https://supabase.com/docs/guides/auth/auth-email-templates).

SMTP mặc định của Supabase chỉ gửi tới các địa chỉ được cho phép và có giới hạn gửi thấp. Với email tên miền doanh nghiệp, cấu hình Custom SMTP trong Supabase để gửi mã tới người đăng ký. Thông tin SMTP đặt tại Supabase, không cần thêm vào backend. Xem [Custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp).

Nếu môi trường local của team đã tắt Confirm email, backend vẫn hỗ trợ: Supabase trả phiên ngay khi tạo tài khoản và màn đăng ký cho phép gửi hồ sơ mà không nhập OTP. Trường hợp này không kiểm chứng được việc người dùng sở hữu email; bật Confirm email khi cần xác minh thật.

## 4. Chạy trên Windows

Chạy các lệnh tại thư mục `E:\pbl6`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps\backend\requirements.txt
.\.venv\Scripts\python.exe -m apps.backend.scripts.check_supabase
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở `http://127.0.0.1:8000`. API docs tại `/api/docs`. Endpoint `/api/v1/health` kiểm tra kết nối và cột onboarding cần thiết. Việc kiểm tra chỉ đọc dữ liệu.

Nếu pip trên Windows báo lỗi xác minh chứng chỉ, dùng `--use-feature=truststore` trong lệnh pip để sử dụng kho chứng chỉ hệ thống; không tắt xác minh TLS.

## 5. Tạo Admin hệ thống đầu tiên

Trong Supabase **Authentication → Users → Add user**, tạo tài khoản Admin của team và xác nhận email. Trigger sẽ tạo hàng tương ứng trong `profiles`. Sau đó chạy SQL sau trong SQL Editor, thay email bằng email Admin vừa tạo:

```sql
update public.profiles
set role = 'system_admin', company_id = null
where email = 'email-admin-cua-team@tenmien.vn';
```

Admin đăng nhập bằng tài khoản đó, mở **Xét duyệt đăng ký**, xem tệp giấy tờ, đối chiếu thông tin và phê duyệt hoặc từ chối có lý do. Web không cho người đăng ký tự chọn role Admin.

## 6. Kiểm tra luồng thật

1. Đăng ký doanh nghiệp, người đại diện và chọn giấy tờ PDF/JPG/PNG tối đa 5 MB mỗi tệp.
2. Gửi mã, nhập mã từ email, đồng ý cam kết và gửi hồ sơ.
3. Người đăng ký thấy màn chờ xét duyệt; quyền doanh nghiệp chưa được cấp.
4. Admin đăng nhập bằng trình duyệt hoặc cửa sổ riêng, xét duyệt hồ sơ.
5. Người đăng ký bấm Cập nhật trạng thái: khi được duyệt sẽ vào trang tổng quan với role Quản trị doanh nghiệp.
6. Đăng xuất, đăng nhập lại để kiểm tra phiên và quyền đã được lưu.

Tài khoản Marketing và Quản lý Marketing dùng luồng nhận lời mời: Quản trị doanh nghiệp mở **Nhân sự → Mời thành viên**, tạo lời mời rồi chia sẻ liên kết kích hoạt. Có danh sách thành viên/lời mời, tìm kiếm, lọc, phân trang, cấp lại mã và thu hồi. Lời mời dùng một lần, hết hạn sau 7 ngày. Mặc định chia sẻ link thủ công, không tự gửi email. Xem [hướng dẫn Nhân sự và SMTP](MEMBERS_SETUP.md).

## 7. Phạm vi hiện tại

Đã triển khai trang chủ công khai, đăng ký doanh nghiệp 4 bước, xác minh email, tải giấy tờ riêng tư, đăng nhập/đăng xuất, kích hoạt tài khoản được mời, phiên mã hoá trong cookie HttpOnly, CSRF, giới hạn thử đăng nhập, đọc profile/role thật, xét duyệt doanh nghiệp và trang tổng quan theo 4 vai trò.

Các nghiệp vụ chiến dịch và nghiệp vụ thủ công bốn vai trò đã có ở migration `006`/`007`/`008`; xem [WEB_PARITY.md](WEB_PARITY.md). AI vẫn để sau. Tài khoản có đổi mật khẩu và thu hồi phiên khác qua Supabase Auth, không có MFA/thiết bị mô phỏng. Trang tổng quan chỉ hiển thị dữ liệu có thật trong database.

Kiểm thử backend:

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps\backend\requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Kiểm tra trình duyệt dùng Edge ở chế độ headless và Supabase giả lập trong tiến trình kiểm thử riêng:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.browser_qa
```

Ảnh kiểm tra nằm trong `test-results/`, không được commit. Kiểm thử không thêm người dùng hoặc dữ liệu vào Supabase thật. Luồng gửi email thật phụ thuộc cấu hình SMTP và cần kiểm tra với tài khoản của team.
