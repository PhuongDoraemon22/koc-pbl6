# Rà soát giao diện workspace — 26/12/2026

## Phạm vi đã rà

- Marketing: tổng quan, thư viện/tạo/sửa chiến dịch, các tab chiến dịch, trợ lý AI, shortlist/quan hệ KOC, hợp tác, nội dung, lịch và kết quả.
- Quản lý Marketing: phê duyệt, toàn bộ chiến dịch, rủi ro, thanh toán/nội dung, theo dõi/SLA, báo cáo, nhật ký và các tab nghiệp vụ.
- Quản trị doanh nghiệp: công ty, nhân sự, thương hiệu, chính sách/quyền, hạn mức, phê duyệt và các bảng kiểm soát.
- Admin: hồ sơ đăng ký, dữ liệu KOC/AI, doanh nghiệp/người dùng, chính sách, giấy tờ, sức khỏe và nhật ký.
- Khám phá KOC và sáu tab chi tiết hồ sơ được mở riêng trên Supabase thật.

Audit bố cục dùng dữ liệu tạm trong PostgreSQL của test, ở 1440 px và 390 px: **200 trạng thái trang, 0 lỗi cắt/chồng/tràn, 0 lỗi JavaScript, 0 ghi ra database ngoài**. Không lưu ảnh chụp. Bộ audit ghi một HTTP 503 duy nhất ở `/ai/forecast` vì app fixture bố cục không nạp AI runtime; endpoint Supabase thật đã được kiểm tra riêng và trả HTTP 200.

Khám phá KOC trên web thật hiển thị 12 hồ sơ và bản đồ; trang không tràn ngang ở 1440 px và 390 px. Sáu tab hồ sơ mở được, hộp thoại không tràn ngang. Một số tab có ít nội dung vì hồ sơ nguồn thiếu dữ liệu, không phải lỗi dựng giao diện.

## Điều chỉnh để màn hình tập trung hơn

- Hạ khoảng đệm bảng desktop từ 16×20 px xuống 12×14 px; mobile từ 14×16 px xuống 10×12 px.
- Thu gọn section quản trị từ 23 px xuống 18 px; giảm khoảng cách dọc giữa section và tiêu đề.
- Thu gọn toolbar lọc, khối chỉ số và các khung phụ; giữ nguyên màu pastel, bóng mềm và cấu trúc menu hiện tại.

## Phần chưa thể coi là hoàn chỉnh

Độ phủ dữ liệu không đổi nhờ chỉnh giao diện. Trong chiến dịch QA, 5/5 KOC có mốc lịch sử, 0/5 có dự báo ER từ model và 0/5 đủ dữ liệu viral. Mục AI học từ kết quả vẫn chờ Actual chiến dịch đúng kỳ; chi tiết ở [checklist chức năng AI](../AI_FUNCTION_CHECKLIST.md).
