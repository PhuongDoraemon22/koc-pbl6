# KOC, shortlist, giá và hợp đồng trên mobile

Giữ nguyên database và giao diện Kivy. App dùng API tìm/hồ sơ KOC và lệnh chiến dịch hiện có; không thêm/sửa SQL, không tự chạy migration, không sinh dữ liệu KOC hoặc gọi dịch vụ thu thập trả phí.

## Mở chức năng

- **KOC ở thanh dưới:** tìm kiếm toàn kho và xem hồ sơ. Chưa gắn chiến dịch thì không có thao tác thêm shortlist.
- **Chiến dịch → chọn một thẻ → KOC:** xem shortlist của chiến dịch và mở **Tìm KOC trong kho** để thêm người vào chiến dịch này.
- **Chi tiết chiến dịch → Hợp đồng:** xem, soạn/sửa hợp đồng và ghi nhận các bước gửi/ký.

Quản lý Marketing và Quản trị doanh nghiệp được xem theo quyền API. Chỉ Marketing đang hoạt động, phụ trách đúng chiến dịch được thực hiện các thao tác ghi. Chiến dịch đóng chỉ đọc. Shortlist và giá chỉ sửa trong các trạng thái lập kế hoạch mà API hiện có cho phép.

## Tìm KOC và shortlist

Tìm theo tên, @username hoặc ngành hàng. Bộ lọc có nền tảng, ngành hàng chính xác, khu vực, giá tham khảo tối đa theo triệu đồng và ER nguồn tối thiểu. Sắp xếp theo người theo dõi, ER, giá hoặc tên; phân trang tại máy chủ, mỗi trang 12 KOC. Số chưa có nguồn hiển thị chưa có, không điền 0 hay điểm AI.

Mở hồ sơ để xem thông tin, giá tham khảo, lịch sử hợp tác và rủi ro có trong doanh nghiệp. Trong phạm vi một chiến dịch, chọn **Thêm / cập nhật shortlist** rồi chọn nhóm Chính, Dự phòng hoặc Rủi ro. Nhóm Rủi ro bắt buộc giải trình ít nhất 3 ký tự. Lưu lại một KOC đã chọn chỉ cập nhật nhóm/ghi chú, không tạo bản trùng.

Không gỡ KOC đã có hợp đồng, thanh toán hoặc nội dung liên quan. Không đổi nhóm khi hợp đồng đã gửi/ký hoặc thanh toán đang chờ duyệt/đã duyệt/đã chi; ghi chú vẫn có thể cập nhật trong giai đoạn cho phép.

## Giá theo chiến dịch

Trong thẻ KOC của shortlist:

1. **Cập nhật giá đàm phán:** chọn KOC báo giá hoặc doanh nghiệp đề nghị, nhập số tiền, bàn giao, hạn và ghi chú. Lịch sử từng đề nghị được giữ; đề nghị mới bỏ giá chốt cũ và đưa KOC về đàm phán theo API web.
2. **Chốt giá:** nhập giá thỏa thuận; app/API kiểm tra hạn mức KOC và ngân sách khả dụng. Đây là giá theo chiến dịch, không sửa giá tham khảo toàn kho.

Hợp đồng đã gửi/ký hoặc các khoản thanh toán đang được bảo vệ sẽ khóa việc đổi giá. Không tự gửi báo giá ra bên ngoài khi lưu biểu mẫu.

## Hợp đồng

Chốt giá trước khi soạn hợp đồng. Biểu mẫu có nội dung bàn giao, các kênh sử dụng (mỗi dòng một kênh), thời hạn 1–120 tháng, độc quyền ngành và liên kết HTTPS tới tệp hợp đồng. Khi sửa, các điều khoản cũ được giữ cho tới khi người dùng đổi.

- Bản nháp → đánh dấu đã gửi.
- Đã gửi → xác nhận đã ký, đưa về bản nháp hoặc hủy.
- Cần liên kết tệp trước khi xác nhận đã ký. Nếu hợp đồng đang gửi mà thiếu liên kết, đưa về nháp để bổ sung rồi gửi lại.
- Đã ký không sửa hoặc chuyển bước tiếp trên mobile. Các nút chỉ ghi nhận trạng thái hiện có; không tự gửi email, tải tệp từ thiết bị hay ký điện tử.

Lưu, thay đổi giá và chuyển bước đều yêu cầu xác nhận. Khi mất phản hồi, app giữ nguyên mã thao tác để thử xác nhận lại, tránh lặp lịch sử báo giá. Khi xung đột, giữ phần đang nhập, tải thông tin mới và yêu cầu xác nhận lại; không tự ghi đè dữ liệu vừa thay đổi từ web.

## Kiểm thử

Các luồng được kiểm thử trên Kivy Windows → FastAPI thật → các RPC/SQL hiện có trên PostgreSQL tạm trong RAM. Dữ liệu thử không được ghi lên Supabase thật. Có kiểm tra tìm/lọc/phân trang, quyền, nhóm rủi ro, khóa giá, ràng buộc gỡ KOC, hợp đồng, chống trùng khi mất phản hồi và xung đột. Chưa nghiệm thu Android/APK hoặc thao tác ghi trên Supabase thật.
