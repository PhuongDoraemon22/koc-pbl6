# QA luồng dự báo và kịch bản — 26/12/2026

## Phạm vi

Đã gọi API forecast đã xác thực và mở trang Kịch bản cho chiến dịch QA đang lưu trên Supabase. Không sửa shortlist, phí, kết quả chiến dịch hay kịch bản đã lưu; thao tác API ghi một sự kiện sử dụng AI như thiết kế hiện tại. Browser smoke không lưu ảnh.

## Kết quả thật trong lần kiểm tra

- API trả HTTP 200 và xử lý đủ **5/5 KOC** trong shortlist.
- **5/5** có ER/lượt xem tham chiếu từ lịch sử có nguồn.
- **0/5** có dự báo ER từ model đủ điều kiện trong lần kiểm tra.
- **0/5** có đủ bộ số liệu nguồn để pilot viral xếp hạng.
- Màn hình cho phương án QA đang mở hiển thị ER lịch sử trung vị **1,44% trên 5 KOC**; mốc lịch sử theo nhóm đang cấu hình là **103.500 lượt xem** và **360 tương tác**. Đây là phép tổng hợp lịch sử, không phải forecast, không phải cam kết hiệu quả. Có **1/1 nhóm** có mốc lịch sử; **0/1 nhóm** đủ mẫu để lập khoảng P25–P75. Một số hồ sơ dùng lịch sử cũ hơn 90 ngày do không có đủ 10 bài gần đây.
- Dữ liệu đối chiếu đến **26/12/2026**. Chưa có nguồn giao dịch đủ điều kiện cho đơn hàng, doanh thu hoặc ROAS.

## Thay đổi đã kiểm tra

- Forecast API trả coverage riêng: shortlist, hồ sơ đã xử lý, ER lịch sử, dự báo ER model, viral ranker, thiếu lịch sử và hồ sơ chưa xử lý.
- Khi model ER được bật nhưng một KOC chưa đủ 10 bài hợp lệ/90 ngày, API vẫn trả mốc ER lịch sử nếu có, đồng thời giữ trạng thái forecast là thiếu điều kiện.
- Trang kịch bản trình bày coverage shortlist và số nhóm có mốc lịch sử/P25–P75; thay số KOC trong bản nháp làm phép tính tham chiếu cập nhật tức thời.
- Browser kiểm tra ở 1440 px, không ghi nhận lỗi JavaScript.

## Cách trình bày trong báo cáo đồ án

Mục 6 có luồng ER lịch sử, điều kiện forecast model và pilot xếp hạng đà tăng view sớm. Lần kiểm tra này chứng minh API/UI hoạt động và kiểm soát dữ liệu thiếu; **không chứng minh độ chính xác forecast hoặc độ phủ viral**. Pilot CatBoost vẫn chỉ là nghiên cứu xếp hạng tăng trưởng view rất sớm, chưa hiệu chuẩn thành xác suất viral.

Mục 7 hỗ trợ đề xuất đội hình, tạo/lưu/so sánh phương án và quy đổi số lượng theo bậc KOC sang mốc thống kê lịch sử. Không gọi các mốc đó là dự báo cho chiến dịch mới. Mọi phí, doanh thu và kết quả thiếu nguồn tiếp tục để trống.
