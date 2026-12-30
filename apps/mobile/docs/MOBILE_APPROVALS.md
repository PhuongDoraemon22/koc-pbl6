# Phê duyệt trên KOC.AI Mobile

Mở lại app sau khi cập nhật mã nguồn. Đăng nhập, chọn một chiến dịch, rồi dùng các tab **Hồ sơ**, **Ngân sách**, **Thanh toán** gần đầu thanh điều hướng ngang trong màn chi tiết. Giữ nguyên giao diện Kivy, tài khoản, API và database hiện có; không có migration mới.

## Hồ sơ

- Marketing phụ trách xem trước kế hoạch/KPI/KOC/chi phí/kịch bản, xác nhận và gửi hồ sơ. Cần KOC chính có giá đã chốt, ngân sách hợp lệ và người duyệt đang hoạt động. App hiển thị điều kiện còn thiếu; API kiểm tra lại trước khi lưu.
- Khi còn chờ duyệt, Marketing phụ trách có thể rút hồ sơ. Không gửi thêm hồ sơ đang chờ khác cho cùng chiến dịch.
- Người duyệt xem **bản chụp đã gửi**, chọn phê duyệt/từ chối/yêu cầu chỉnh sửa và xác nhận. Không có quyết định chọn sẵn. Từ chối hoặc yêu cầu sửa cần lý do ít nhất 3 ký tự trên mobile.
- Quản lý Marketing duyệt cấp 1. Nếu vượt ngưỡng cấu hình, API tự chuyển lên Quản trị doanh nghiệp; nếu không, hoàn tất cấp 1 theo nghiệp vụ hiện có. Ủy quyền cấp 1 chỉ hiển thị khi còn hiệu lực và người ủy quyền là Quản lý Marketing đang hoạt động.
- Không tự duyệt, không quyết định hồ sơ cũ đã bị thay thế, không duyệt sai cấp. Nếu kế hoạch hiện tại khác bản chụp, Marketing cần đối chiếu lại trước khi xét duyệt. Lịch sử giữ riêng từng quyết định, lý do, người/cấp duyệt và ngày xử lý.

## Ngân sách

- Marketing phụ trách tạo đề nghị **Bổ sung ngân sách** hoặc **Chuyển từ dự phòng**, nhập số tiền theo triệu đồng và lý do. Chuyển dự phòng không tăng tổng ngân sách. Đề nghị còn chờ có thể rút bởi người đề nghị.
- Quản lý Marketing/Quản trị doanh nghiệp duyệt hoặc từ chối theo API; không tự duyệt đề nghị của mình. App hiển thị số tiền/lý do đề nghị, phản hồi và ngân sách mới sau khi tải lại.
- Ngân sách/dự phòng chỉ thay đổi sau giao dịch duyệt thành công. Không cập nhật giả trên thiết bị trước khi API xác nhận.

## Thanh toán

- Marketing phụ trách thêm đợt thanh toán cho KOC đã có trong chiến dịch: tên đợt, số tiền, hạn, có phải đợt cuối. Tổng các đợt chưa bị từ chối không được vượt phí KOC đã chốt.
- Khi hợp đồng đã ký, gửi duyệt đợt dự kiến hoặc bị từ chối. API áp dụng ngưỡng cần duyệt hiện có; khoản dưới ngưỡng có thể chuyển sang đã duyệt ngay khi gửi.
- Quản lý Marketing/Quản trị doanh nghiệp duyệt/từ chối khoản đang chờ, không tự duyệt chiến dịch do mình phụ trách. Từ chối có lý do; Marketing có thể gửi lại sau đối soát.
- Chỉ Marketing phụ trách xác nhận **đã thanh toán** cho khoản đã duyệt. Đợt cuối yêu cầu nội dung của KOC đã đăng đủ và kết quả tuân thủ gần nhất đạt/được chấp nhận. App hiển thị lý do khi chưa đủ điều kiện.
- Đây là ghi nhận trạng thái nghiệp vụ, không phải chức năng chuyển tiền qua ngân hàng/cổng thanh toán.

## Khi có lỗi

Lỗi lưu giữ nguyên phần nhập. Khi mất phản hồi sau khi giao dịch có thể đã lưu, nút **Thử xác nhận lại** gửi lại đúng mã thao tác và dữ liệu để tránh trùng; các trường tạm khóa trong lúc chưa rõ kết quả. Không tự gửi lại quyết định trong nền.

Lỗi xung đột yêu cầu tải phiên bản mới. App giữ lựa chọn/lý do, hiển thị lại thông tin hồ sơ/số tiền/cấp duyệt và bỏ xác nhận trước đó. Người dùng phải kiểm tra và xác nhận lại; nếu trạng thái hoặc quyền không còn hợp lệ, không thể gửi. Chiến dịch đóng chỉ đọc.

## Kiểm thử

Các kiểm thử tự động dùng dữ liệu giả lập hoặc PostgreSQL trong RAM, không dùng tài khoản/dữ liệu Supabase thật. Luồng Kivy → FastAPI → RPC đã được kiểm tra trên Windows; chưa build APK hoặc nghiệm thu trên điện thoại. Mã chạy app không chứa công cụ hay dữ liệu kiểm thử và không đọc service key Supabase.
