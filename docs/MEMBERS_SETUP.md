# Nhân sự và lời mời thành viên

Module dùng dữ liệu thật từ Supabase, không cần seed. Trang chủ và phong cách đăng nhập/đăng ký được giữ nguyên.

## 1. Cập nhật Supabase

Chạy `database/supabase/004_member_invitations.sql` trong SQL Editor sau `001_init_schema.sql` và `003_auth_onboarding.sql`. Không cần chạy `002_seed_demo.sql`. File `004` không tạo tài khoản, lời mời hay dữ liệu minh họa; lời mời cũ được bổ sung hạn dùng bằng ngày tạo cộng 7 ngày.

Migration bổ sung thời hạn/trạng thái gửi email, giao dịch mời/cấp lại/thu hồi và RPC nhận lời mời có kiểm tra mã hiện hành. Backend mới cần đi cùng migration `004`; RPC nhận lời mời hai tham số của bản cũ bị ngừng cấp quyền thực thi cho service role.

Kiểm tra chỉ đọc, không thêm dữ liệu:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.check_supabase
```

`/api/v1/health` cũng kiểm tra các cột mới. Nếu chưa chạy migration, giao diện báo tên file cần cập nhật, không tự chuyển sang dữ liệu giả.

## 2. Dùng ngay, chưa cần SMTP

Trong `.env`, có thể giữ mặc định:

```dotenv
PUBLIC_URL=http://127.0.0.1:8000
INVITATION_EMAIL_MODE=manual
```

1. Đăng nhập bằng **Quản trị doanh nghiệp** của doanh nghiệp đã được duyệt và đang hoạt động.
2. Mở **Nhân sự → Mời thành viên**, nhập email, họ tên (tùy chọn), chọn Marketing hoặc Quản lý Marketing.
3. Tạo lời mời, sao chép liên kết rồi gửi riêng cho đúng người. Chế độ này **không gửi email**.
4. Người nhận mở liên kết, nhập họ tên và đặt mật khẩu để kích hoạt. Email/mã mời được điền sẵn; có thể nhập tay tại `/auth/activate`.
5. Với tài khoản đã có, chưa thuộc doanh nghiệp, đang hoạt động và có role mặc định Marketing: chọn **Dùng tài khoản KOC.AI đã có**, nhập mật khẩu hiện tại. Không đặt lại mật khẩu. Tài khoản đang chờ xét duyệt hồ sơ doanh nghiệp không thể nhận lời mời.
6. Quay lại danh sách, tải lại: lời mời chuyển **Đã kích hoạt**, người nhận xuất hiện trong tab **Thành viên**.

Họ tên trên lời mời chỉ dùng để điền sẵn và gửi email. Với tài khoản đã có, tên hồ sơ hiện tại được giữ nguyên. Quy tắc mật khẩu kích hoạt hiện tại: 8-128 ký tự, chữ hoa, chữ thường, số và ký tự đặc biệt.

Link `127.0.0.1` chỉ mở trên chính máy chạy backend. Khi chia sẻ cho máy khác, dùng địa chỉ triển khai phù hợp trong `PUBLIC_URL`, khởi động lại backend và tải lại danh sách để lấy link mới. Khi public Internet, dùng HTTPS và `COOKIE_SECURE=true`.

## 3. Gửi email tự động (tùy chọn)

Đây là SMTP của **email mời thành viên do backend gửi**, riêng với cấu hình SMTP trong Supabase dùng cho OTP đăng ký.

```dotenv
INVITATION_EMAIL_MODE=smtp
SMTP_HOST=smtp.nha-cung-cap.vn
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=ten-dang-nhap
SMTP_PASSWORD=mat-khau-ung-dung
SMTP_FROM=KOC.AI <loimoi@tenmien.vn>
```

Dùng `SMTP_SECURITY=ssl` và cổng tương ứng của nhà cung cấp nếu yêu cầu SSL ngay từ đầu. Backend xác minh chứng chỉ TLS; không hỗ trợ gửi không mã hóa. Không đưa mật khẩu SMTP vào Git hoặc frontend. Khởi động lại backend sau khi đổi cấu hình.

Trạng thái **Máy chủ email đã nhận** chỉ xác nhận SMTP chấp nhận thư, không bảo đảm thư vào hộp thư đến. Nếu gửi thất bại, lời mời vẫn được lưu; có thể chia sẻ link hoặc cấp lại. Không cấu hình SMTP đồng nghĩa không có email tự động, kể cả đã cấu hình OTP ở Supabase.

## 4. Quy tắc nghiệp vụ và quyền

- Chỉ Quản trị doanh nghiệp đang hoạt động được xem/quản lý danh sách này. Admin hệ thống không được dùng API này để mời thay doanh nghiệp; các vai trò khác không có nút và bị chặn ở backend.
- Chỉ mời Marketing hoặc Quản lý Marketing. API không nhận `company_id` từ người dùng; database xác định doanh nghiệp từ profile đã xác thực.
- Một email chỉ có một lời mời chưa nhận/chưa thu hồi trong cùng doanh nghiệp. Lời mời hết hạn cần cấp lại hoặc thu hồi trước khi tạo mới.
- Lời mời có hiệu lực 7 ngày. Cấp lại sinh mã mới, gia hạn 7 ngày và vô hiệu hóa mã/link cũ; có hộp thoại xác nhận trước khi làm.
- Thu hồi vô hiệu hóa mã/link. Không cấp lại lời mời đã thu hồi hoặc đã nhận; có thể tạo lời mời mới sau khi thu hồi.
- Email đã thuộc doanh nghiệp hoặc tài khoản không đủ điều kiện sẽ bị từ chối. Vai trò và doanh nghiệp không lấy từ metadata công khai của Supabase Auth.
- RPC kiểm tra lại quyền, công ty hoạt động, email, hạn và mã khi giao dịch nhận lời mời chạy. Việc đổi role/profile và đánh dấu đã nhận cùng một transaction.
- Mã/link là thông tin nhạy cảm. API dùng `no-store`; mã không đưa vào audit log. Link dùng URL fragment, được xóa khỏi thanh địa chỉ sau khi điền form. Chỉ chia sẻ riêng cho người nhận.
- Chưa có sửa vai trò, khóa/xóa nhân viên trong module này. Danh sách thành viên hiện là chỉ đọc.

## 5. Mã nguồn và kiểm thử

| Phần | Vị trí |
| --- | --- |
| Nghiệp vụ, schema | `apps/backend/app/modules/members/` |
| Gửi email, tạo link | `apps/backend/app/services/invitation_email.py` |
| API | `apps/backend/app/api/routes.py` |
| Template | `apps/web/templates/shared/members_panel.html` |
| Giao diện và tương tác | `apps/web/static/css/members.css`, `apps/web/static/js/members.js` |
| SQL | `database/supabase/004_member_invitations.sql` |

API: `GET /api/v1/members` (view, page, page_size, search, role, status), `POST /api/v1/members/invitations`, `POST /api/v1/members/invitations/{id}/resend`, `POST /api/v1/members/invitations/{id}/revoke`. POST yêu cầu cookie phiên và CSRF, có giới hạn tần suất.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.members_qa
```

Kiểm thử trình duyệt dùng Edge headless và fixtures trong server riêng, không ghi Supabase thật hay gửi email. Ảnh ở `test-results/`.

Kiểm tra migration trên PostgreSQL cô lập bằng PGlite (cần Node; chỉ là công cụ kiểm thử, không phải dependency ứng dụng):

```powershell
npm install --prefix .local/frontend-tools --no-audit --no-fund @electric-sql/pglite prettier gsap
node apps/backend/scripts/members_sql_qa.mjs
```

Script chạy nguyên migration `001`, `003`, `004`, kiểm tra RLS, grants, cách ly doanh nghiệp, hết hạn, cấp lại, thu hồi và nhận một lần. `auth.users`, `auth.uid()` và `storage.buckets` được mô phỏng để chạy local; không thay thế kiểm tra Supabase Auth/SMTP thật. Dùng tài khoản/email thật của team để nghiệm thu sau khi chạy migration.
