# Bàn giao redesign UI/UX KOC.AI — 30/12/2026

## Phạm vi

Đã triển khai một lớp giao diện dùng chung cho các màn hình làm việc của Marketing, Quản lý Marketing, Quản trị doanh nghiệp và Admin hệ thống. Lớp này được bật theo route và chỉ áp dụng lên vùng nội dung; Dashboard Marketing, Dashboard chiến dịch và Dashboard tổng quan các vai trò được loại khỏi lớp giao diện mới.

Đây là lượt cải thiện trực tiếp trên source, không phải mockup. Phần tập trung sâu nhất là Khám phá KOC và luồng nội dung/Shotlist. Các màn hình nghiệp vụ còn lại nhận cách trình bày chung cho tiêu đề, thẻ, biểu mẫu, điều hướng, bảng và trạng thái.

## Những gì đã thay đổi

- Tạo `apps/web/static/css/product-ux.css` cho khoảng cách, trạng thái rỗng/lỗi/đang tải, focus bàn phím, bảng và màn hình hẹp. Các nút, thẻ và bề mặt clay 3D hiện có được giữ nguyên; không áp bộ nút phẳng mới lên giao diện.
- Áp dụng stylesheet vào khung `workspace.html`. `marketing.js` và `workspace.js` chỉ bật lớp mới ở các trang làm việc. Những selector của stylesheet đều yêu cầu `body.product-ux-surface`, nên Dashboard không nhận các quy tắc này.
- Khám phá KOC: thẻ AI có ảnh đại diện, tài khoản, ngành, người theo dõi, tương tác, phí, lý do gợi ý và phần căn cứ có thể mở rộng. Bộ lọc nâng cao tách khỏi phần tìm kiếm chính; các nút chọn, so sánh, theo dõi, mở hồ sơ và thêm vào danh sách dùng tên dễ hiểu hơn.
- Hồ sơ KOC và bản đồ: làm rõ số liệu có nguồn và trạng thái thiếu dữ liệu. Khi nhiều KOC rơi sát nhau trên bản đồ, gom thành cụm có số lượng; bấm cụm để mở danh sách đúng nhóm KOC đó. Tất cả hồ sơ vẫn có trong danh sách mở rộng. Không đổi dữ liệu hay cách tính các trục.
- Chiến dịch: tinh gọn tiêu đề, thanh tiến trình, tab và vùng AI; giữ liên kết qua lại giữa chiến dịch, tìm KOC, danh sách đã chọn, phương án và nội dung.
- Shotlist: khi đầu ra đủ cấu trúc, mỗi cảnh có vùng sửa riêng và nút viết lại cảnh. Nội dung cảnh đồng bộ với bản Shotlist đầy đủ; bản đầy đủ có thể mở để sửa. Các thao tác dùng làm bản nháp, tải xuống, sao chép và kiểm tra nội dung vẫn hiện cùng đầu ra.
- Ngôn ngữ: thay một số nhãn như “Shortlist”, “ER”, “model” và “coverage” trong luồng người dùng bằng “danh sách đã chọn”, “tỷ lệ tương tác”, “mô hình dự báo” hoặc “tình trạng dữ liệu”. Các mã nội bộ và tên trường API không đổi.
- Màn hình Quản lý/Doanh nghiệp/Admin: áp dụng cùng quy tắc về phân cấp tiêu đề, trạng thái menu, khoảng cách và bảng có thể cuộn ngang trên màn hình nhỏ.

## Kiểm tra

- `node --check` thành công trên 12 tệp JavaScript đã thay đổi.
- `node --test apps/web/tests/role_overview.test.mjs apps/web/tests/api_reads.test.mjs`: 13 kiểm thử đạt, 0 thất bại.
- Máy chủ local trả HTTP 200 cho `/static/css/product-ux.css` với kiểu nội dung CSS.
- Dựng thử bản đồ với 60 hồ sơ gần cùng tọa độ: bản đồ gộp điểm thành cụm và vẫn giữ đủ cả 60 hồ sơ trong danh sách để mở.
- `git diff --check`: không có lỗi khoảng trắng; Git chỉ in cảnh báo chuẩn hóa LF/CRLF trên Windows.
- Đã kiểm tra đường đi trong mã để xác nhận lớp CSS bị tắt ở Dashboard. Bộ kiểm thử vai trò cũng đạt.
- Chưa thực hiện kiểm tra trực quan bằng trình duyệt đã đăng nhập, chưa chụp so sánh Dashboard và chưa xác minh các API bằng dữ liệu tài khoản thật trong lượt này. Vì vậy chưa thể xác nhận mọi thao tác giao diện bằng kiểm thử thủ công.

## Giới hạn còn lại

- Bản đồ Khám phá KOC vẫn tải hết các trang kết quả theo bộ lọc để giữ đúng phạm vi điểm trên bản đồ; gợi ý AI cũng đợi tập kết quả đó. Đây là độ trễ dữ liệu hiện có. Lượt redesign không thu hẹp tập ứng viên hoặc thay đổi cách xếp hạng để che độ trễ.
- Thời gian phản hồi API và tác vụ AI phụ thuộc backend. Lớp giao diện làm rõ trạng thái đang tải/lỗi nhưng không làm mô hình hoặc truy vấn chạy nhanh hơn.
- Phần Shotlist chỉ chia thành thẻ cảnh khi đầu ra đạt cấu trúc mà backend đánh dấu hoàn chỉnh. Nếu chưa đạt, người dùng vẫn có thể sửa bản đầy đủ; không tự chia cảnh dựa trên phỏng đoán.
- Một số màn hình chưa được quan sát trực tiếp với dữ liệu thật. Cần chạy luồng kiểm thử bên dưới trước khi chốt giao diện.

## Luồng để kiểm thử như người dùng

1. Đăng nhập tài khoản Marketing, mở một chiến dịch và đi tới **Khám phá KOC**. Nhập tên sản phẩm, ngành hàng và vài câu mô tả khách hàng/phong cách; bấm **Tìm KOC phù hợp**.
2. Ở kết quả AI, kiểm tra ảnh đại diện, lý do gợi ý, phí và tương tác. Mở **Thông tin và bài viết làm căn cứ**, rồi mở hồ sơ KOC để xem ngày đo và nguồn.
3. Mở bản đồ, đổi trục, chọn một điểm để mở hồ sơ; so sánh vài KOC, theo dõi một hồ sơ và thêm KOC vào danh sách chiến dịch. Vào **Danh sách đã chọn** kiểm tra nhóm chính/dự phòng và ngân sách.
4. Trong chiến dịch, mở khu vực tạo nội dung. Chọn **Shotlist video**, KOC, thời lượng và giọng văn; tạo bản nháp. Sửa một cảnh, viết lại đúng cảnh đó, mở **Chỉnh sửa toàn bộ Shotlist** và kiểm tra hai vùng vẫn đồng bộ. Thử sao chép, tải xuống, kiểm tra nội dung và dùng làm bản nháp.
5. Đăng nhập lần lượt vai trò Quản lý Marketing, Quản trị doanh nghiệp và Admin hệ thống; mở vài trang nghiệp vụ, kiểm tra menu đang chọn, bảng, nút thao tác, trạng thái rỗng và lỗi. Thu nhỏ cửa sổ để xác nhận bảng cuộn ngang và nút không tràn.
6. Quay lại Dashboard của từng vai trò và Dashboard chiến dịch để xác nhận chúng vẫn giống giao diện hiện tại. Nếu thấy thay đổi, chụp ảnh cả route và kích thước cửa sổ để khoanh vùng selector.

