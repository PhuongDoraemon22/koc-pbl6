# Tài khoản demo trên Supabase

Script `apps/backend/scripts/create_demo_accounts.py` tạo một doanh nghiệp **Doanh nghiệp Demo PBL6** đang hoạt động và đủ bốn tài khoản:

- Marketing, Quản lý Marketing, Quản trị doanh nghiệp: cùng doanh nghiệp demo.
- Admin hệ thống: không gắn doanh nghiệp, có quyền quản trị thật trên toàn project.

Tài khoản được tạo qua Supabase Auth Admin API, sau đó cập nhật role/company trong bảng `profiles` bằng service key ở backend. Không có đăng nhập tắt, mật khẩu hardcode hay cơ chế lấy quyền từ metadata signup. Email đã được xác nhận để thử giao diện, không cần OTP và không gọi API gửi thư mời. Địa chỉ `example.org` chỉ là địa chỉ thử nghiệm, không phải hộp thư của team; không dùng để kiểm tra gửi thư hoặc quên mật khẩu.

## Chạy

Phải cấu hình `.env` với đúng project và đã chạy schema/onboarding. Cần thêm migration `004` nếu muốn thử Nhân sự.

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.create_demo_accounts --create
```

Lệnh này **ghi dữ liệu vào Supabase đang cấu hình**, gồm một tài khoản Admin hệ thống. Không dùng trên project production. Không sửa, đặt lại mật khẩu hoặc xóa bất kỳ tài khoản có sẵn nào.

Email có hậu tố ngẫu nhiên để tránh trùng. Mỗi tài khoản có mật khẩu ngẫu nhiên riêng. Thông tin đăng nhập được in ra terminal và lưu trong `.local/demo_accounts.json`, đã nằm ngoài Git qua `.gitignore`. Không đưa file này vào tài liệu công khai, frontend, ảnh chụp hoặc dữ liệu train.

Sau lần tạo đầu tiên, chạy lại lệnh để xác minh đăng nhập và quyền mà không tạo thêm tài khoản hoặc đổi mật khẩu:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.create_demo_accounts
```

Mở `/auth/login` để đăng nhập. Dùng Quản trị doanh nghiệp để thử **Nhân sự**, dùng Admin hệ thống để thử **Xét duyệt đăng ký**. Các module chưa triển khai vẫn bị vô hiệu hóa. Không cần chạy `002_seed_demo.sql`.

Muốn có dữ liệu nghiệp vụ để thử ngay mà không nhập tay, chạy `database/supabase/005_seed_business_demo.sql` trong SQL Editor. Xem [bộ dữ liệu mẫu nghiệp vụ](BUSINESS_DEMO_DATA.md); file này không tạo KOC/AI giả và không đổi các tài khoản/mật khẩu đã có.

## Dữ liệu và an toàn

Chỉ thêm doanh nghiệp và tài khoản demo, không thêm KOC, chiến dịch, ngân sách hay dataset/model AI. Doanh nghiệp/profile có `metadata.is_demo = true`, `metadata.demo_batch_id`; đây là nhãn dữ liệu kiểm thử, không phải điều kiện cấp quyền. Khi xây pipeline AI về sau, cần loại dữ liệu demo/kiểm thử khỏi nguồn train và đánh giá.

Trước khi triển khai công khai, xóa hoặc khóa các tài khoản demo, đặc biệt Admin hệ thống, hoặc thay bằng tài khoản thật của team với mật khẩu mới. File local chứa mật khẩu cũ sẽ không còn đúng sau khi bạn đổi mật khẩu qua Supabase.

Nếu tạo dở do mất kết nối, script giữ ID và mật khẩu các tài khoản đã tạo trong file local, đặt `complete = false` và không tự xóa dữ liệu hay tiếp tục tạo trùng. Cần kiểm tra các ID của đúng đợt demo trước khi xử lý tiếp; không xóa file để tạo lại một cách mù quáng.
