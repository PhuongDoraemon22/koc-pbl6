# Kịch bản kiểm tra người dùng: Khám phá KOC → Shotlist

## Mục tiêu

Kiểm tra luồng Marketing tìm KOC từ brief, xem căn cứ, thêm shortlist rồi tạo Shotlist theo chiến dịch và một KOC cụ thể. Kịch bản ghi nhận trải nghiệm thật trên máy; không xem điểm tương đồng là xác suất thành công.

## Trước khi bắt đầu

1. Mở `http://127.0.0.1:8000/app`, đăng nhập bằng tài khoản Marketing phụ trách chiến dịch.
2. Tải lại trang bằng `Ctrl+F5` nếu vừa cập nhật source.
3. Dùng một chiến dịch bản nháp có brief đủ thông tin sản phẩm, mục tiêu, khách hàng, nền tảng và các tuyên bố đã được thương hiệu xác nhận. Không dùng brief chứa công dụng chưa kiểm chứng.

## A. Tìm và xem KOC

1. Mở **Khám phá KOC** và nhập brief, ví dụ: `Giới thiệu son dưỡng cho người trẻ Việt Nam; video TikTok gần gũi, quay trải nghiệm sản phẩm và mời xem thông tin chính thức. Không hứa hẹn hiệu quả y tế.` Chọn ngành **Mỹ phẩm**, nền tảng **TikTok**, để trống trần phí nếu chưa có báo giá.
2. Bấm **Gợi ý KOC phù hợp**.
3. Mở mục **Nội dung đối chiếu** của từng kết quả. Bấm ít nhất một link nguồn để xác nhận bài gốc mở đúng tài khoản và nội dung.
4. Kiểm tra số bài đối chiếu, mốc bài mới nhất, phí tham khảo và giải thích thứ hạng. Nếu thiếu phí hoặc chỉ số, xác nhận UI ghi **Cần hỏi báo giá/Chưa đủ dữ liệu**, không hiện `0` thay thế.
5. Mở **Xem hồ sơ & phân tích**, kiểm tra AF, PP, CES, PF, Fit và lý do thiếu từng chỉ số. Chụp ảnh kết quả gợi ý cùng phần bằng chứng; không cần chụp thông tin cá nhân.
6. Quay lại, thêm một hồ sơ có bài công khai vào shortlist của chiến dịch.

## B. Tạo, sửa và xuất Shotlist

1. Mở chiến dịch → **Nội dung → Bài đăng**.
2. Trong khung **AI viết nội dung & kịch bản**, chọn **Shotlist video**, nền tảng TikTok, giọng văn và thời lượng **30 giây**. Chọn KOC vừa thêm vào shortlist.
3. Bấm **Tạo nội dung** và chờ model local hoàn tất. Nếu có thông báo đang chuẩn bị model, có thể làm bước khác rồi bấm **Kiểm tra lại**.
4. Kiểm tra Shotlist có ba cảnh, đủ các mục tiêu/hình ảnh/hành động/góc quay/thoại/chữ/thời lượng/sản phẩm/CTA/ghi chú; tổng thời lượng phải bằng 30 giây. Mở link bài công khai được ghi là tham khảo để xác nhận nguồn của KOC.
5. Sửa một câu trong textarea. Nếu cấu trúc Shotlist hợp lệ, bấm **Viết lại cảnh này** ở một cảnh. Xác nhận các cảnh còn lại được giữ và tổng thời lượng vẫn bằng 30 giây. Nếu cấu trúc chưa hợp lệ, sửa đủ ba cảnh và thời lượng trước khi thử lại.
6. Bấm **Tải xuống .txt** và mở file để kiểm tra nội dung. Dùng **Kiểm tra nội dung này** để xem cảnh báo về từ bắt buộc, từ cần tránh và thông tin sản phẩm.
7. Bấm **Dùng làm bản nháp nội dung**, xác nhận KOC và lưu. Kiểm tra nội dung được lưu ở trạng thái nháp, chưa tự đăng hoặc gửi duyệt.

## Ảnh nên chụp

- **Ảnh 1:** danh sách gợi ý KOC kèm một lý do và số bài đối chiếu.
- **Ảnh 2:** chi tiết KOC, phần chỉ số thiếu có giải thích và ít nhất một bằng chứng nguồn.
- **Ảnh 3:** Shotlist ba cảnh, KOC được chọn và trạng thái kiểm tra tổng thời lượng.
- **Ảnh 4:** sau khi viết lại riêng một cảnh, thể hiện các cảnh khác còn nguyên.
- **Ảnh 5:** nội dung đã được lưu thành bản nháp trong chiến dịch.

## Gửi lại để sửa tiếp

Gửi ảnh 1–4 và ghi lại: chiến dịch/ngành đã chọn, tên KOC hiển thị, thời gian chờ ước lượng, cảnh nào được viết lại, tổng giây trước/sau, link bài có mở đúng không, cùng thông báo lỗi nếu có. Ảnh 5 chỉ cần gửi nếu lưu nháp gặp lỗi. Không gửi mật khẩu, token, hoặc dữ liệu khách hàng riêng tư.

## Giới hạn cần nhớ

Model local tạo bản nháp, không bảo đảm nội dung đúng tuyệt đối. Tín hiệu phong cách dựa trên tối đa ba caption có nguồn, không phải thống kê đầy đủ về phong cách KOC. Kiểm tra cấu trúc không đánh giá chất lượng sáng tạo hoặc độ chính xác của tuyên bố sản phẩm. Các điểm AF/PP/CES/PF/Fit chỉ dùng khi đầu vào đạt điều kiện; bài kiểm tra này không yêu cầu điền điểm còn thiếu bằng giá trị giả.
