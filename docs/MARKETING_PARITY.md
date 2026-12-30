# Đối chiếu Marketing với HTML gốc

**Bảng hiện tại ngày 27/10/2026:** xem [MARKETING_AUDIT.md](MARKETING_AUDIT.md). Bản rà soát mới đọc 30 hàm render sau các phần ghi đè cuối HTML, đối chiếu thao tác thực tế và chỉ rõ chênh lệch 12 loại báo cáo gốc với 6 bộ xuất hiện tại, các phần AI/bộ nhớ và tích hợp còn thiếu.

Phần bên dưới được giữ làm lịch sử trước `007`/`008`; không dùng cột “còn thiếu” của bảng lịch sử để kết luận trạng thái hiện tại.

> Bảng dưới là mốc đối chiếu trước migration `007`/`008`. Tiến độ mới cho cả bốn vai trò, các thao tác đã nối ghi dữ liệu và phần AI để sau được cập nhật tại [WEB_PARITY.md](WEB_PARITY.md).

## Chuẩn nghiệm thu

Nguồn: `KOC.AI Studio — theo vai trò (v16).html`. Phải đọc cả các đoạn mở rộng phía cuối file: menu được gộp lại qua `HUB`, `GR`, `SUBHUB`; nhiều màn hình bị ghi đè nhiều lần. Chỉ đọc các hàm `mhome`, `mcamp`, `mkam` đầu file sẽ bỏ sót phần lớn nghiệp vụ.

Thay sidebar bằng điều hướng ngang **không** đồng nghĩa được giản lược nội dung. Bộ màu, font, viền, bóng, trạng thái và thuật ngữ tiếng Việt tiếp tục dùng từ thiết kế gốc. Không nhúng nguyên HTML/iframe vào sản phẩm.

## Phân biệt tiến độ

- **Có màn hình/đọc thật**: mở được, lấy dữ liệu hiện có của đúng doanh nghiệp, không đồng nghĩa mọi nút ghi dữ liệu đã hoạt động.
- **Ghi thật**: có kiểm tra đầu vào, phân quyền, CSRF và lưu Supabase.
- **Còn thiếu**: cần tiếp tục triển khai, không được báo đã hoàn thành chức năng chỉ vì đã có menu hoặc bảng.

Bản trước đợt đối chiếu này mới có shell, tổng quan/công việc, danh sách và 6 tab đọc chiến dịch. Hiện có 24 màn con, wizard tạo/sửa và nghiệp vụ Chiến dịch không phụ thuộc KOC/AI qua migration `006`. **Chưa đạt ngang toàn bộ Marketing của prototype**: KOC/hợp tác/nội dung/kết quả còn các thao tác cần triển khai như bảng dưới.

## Bảng đối chiếu

| Nhóm / mã màn gốc | Nội dung đã bổ sung | Còn thiếu để ngang prototype |
| --- | --- | --- |
| Studio `mhome`, `inbCard` | Công việc, hạn, chiến dịch gần đây, hộp thư | KPI tổng toàn doanh nghiệp, cảnh báo tổng hợp đầy đủ và ẩn 1 ngày |
| Tìm KOC `mkam` | Lọc tên/nền tảng/ngành/khu vực/phí/ER, sắp xếp, phân trang, thẻ/bảng | Mô tả ngôn ngữ tự nhiên, chọn nhiều ngành, bộ lọc audience/tầm cỡ/độ tin cậy/fit/phong cách, chip điều kiện và thao tác hàng loạt |
| Tìm kiếm đã lưu `st.ss` | Lưu/áp dụng/xóa bộ lọc ở trình duyệt | API đồng bộ bộ lọc theo tài khoản; tên tự đặt |
| Theo dõi KOC `st.wl` | Xem KOC hiện có trong CRM | Theo dõi cá nhân, bỏ theo dõi, ẩn/khôi phục KOC; CRM không được coi là watchlist cá nhân |
| So sánh `cmpT` | So sánh tối đa 3 hồ sơ theo dữ kiện đã có | Tô tiêu chí tốt nhất, so sánh score/độ tin cậy khi có dữ liệu thật |
| Hồ sơ `mkoc` | Thông tin, audience, nội dung, bằng chứng rủi ro, link kênh an toàn | Biểu đồ audience, nội dung liên quan, KOC tương tự, ghi chú và lưu hành động |
| Shortlist `mshort` | Ba nhóm chính/dự phòng/cần theo dõi; phí chốt và ngân sách KOC | Thêm/gỡ/kéo đổi nhóm, lý do giữ KOC rủi ro, sao chép nhóm dự phòng, audit |
| CRM `mrel` | Pipeline và lịch hẹn lại/ghi chú đã lưu | Đổi stage, cập nhật ghi chú/lịch liên hệ, lịch sử chăm sóc, mức độ quan hệ |
| Danh sách `mcl` | Tìm/lọc/phân trang, thẻ/bảng/board/Gantt, KPI toàn doanh nghiệp, cam kết/kiểm tra tự động trên thẻ; mở để sửa lịch, nhân bản qua wizard | Gantt theo trang; kéo thả trực tiếp và tổng hợp khối lượng lớn cần tối ưu thêm |
| Tạo/sửa bản nháp `mnew` | **Ghi thật**: 5 bước, mẫu, nhân bản cấu hình, sửa bản nháp của mình, lưu/hủy và bảo vệ thay đổi chưa lưu; kiểm tra xung đột phiên bản, giữ nhãn demo/KPI khác/dự phòng cũ | AI phân tích brief chờ mô hình; wizard chỉ sửa draft, hồ sơ đang chờ phải rút trước khi điều chỉnh |
| Bảng điều khiển `mcd` | **Ghi thật** ghi chú/công việc/mốc/chi phí, sửa mục tiêu/KPI/brief/lịch; ngân sách/cam kết/thanh toán; chuyển bước có kiểm tra điều kiện và lịch sử | Chặng cần hồ sơ KOC/nội dung/số đo thật không cho tự vượt bước |
| Sẵn sàng `chkH` | **Ghi thật** 4 xác nhận thủ công, người/thời điểm/lịch sử; 8 kiểm tra server từ dữ liệu | Chờ KOC/hợp đồng/thanh toán/tuân thủ thật để hoàn tất các kiểm tra phụ thuộc |
| Kịch bản `mplan`, `mstr`, `msim` | **Ghi thật** tạo/sửa/nhân bản/xóa/chọn, phân bổ ngân sách, nền tảng/định dạng/nhu cầu nhóm KOC, so sánh phương án | Dự báo kết quả/rủi ro/độ tin cậy và tối ưu chọn KOC chờ dữ liệu/mô hình thật |
| Hồ sơ duyệt `mpk` | **Ghi thật** snapshot bất biến/gửi/rút/gửi lại nguyên tử, duyệt cấp 1/cấp cao, sửa/từ chối, SLA/nhắc thủ công và kiểm tra khác biệt sau duyệt | Chờ KOC thật mới gửi được; quyết định một phần từng KOC/so chuẩn AI và cron nhắc tự động chưa triển khai |
| Ngân sách/điều kiện `mbq` | **Ghi thật** gửi/rút/xem phản hồi, duyệt nguyên tử, điều kiện thêm/sửa/giao người/hạn/báo cáo/xác nhận/mở lại | Thông báo hiện trong ứng dụng, không có email/SMS |
| Trao đổi duyệt `mcd` tab `qa` | **Ghi thật** người duyệt hỏi, Marketing trả lời, thông báo; đọc quyết định từng KOC | Thay KOC có lý do chờ hồ sơ KOC thật |
| Hồ sơ hợp tác `mhs` | Hành trình 7 chặng/KOC, phí và thanh toán, liên kết bước tiếp | Chọn hồ sơ sâu, cập nhật trạng thái và trao đổi ngay trong hồ sơ |
| Điều phối `mco` | Bảng tổng hợp giá/hợp đồng/nội dung/thanh toán | Tác vụ chặn và hành động hàng loạt |
| Đàm phán `mnego` | Giá hai bên, giá chốt, lịch sử offer/bàn giao/hạn | Thêm offer, chốt giá, liên hệ, mẫu tin nhắn, audit |
| Hợp đồng `mct` | Bàn giao, quyền kênh/thời hạn, độc quyền, ký, tệp hiện có | Tạo/sửa/gửi/xác nhận hợp đồng, upload/tải tệp qua Storage và quyền tương ứng |
| Thanh toán `mpay` | Các đợt, đã chi/chờ duyệt, điều kiện và hạn | Tạo đợt/gửi duyệt/xác nhận chi, kiểm tra hợp đồng/tuân thủ/ngưỡng |
| Brief `mbr` | Brief theo nội dung/KOC, sao chép, quy tắc thương hiệu | Tự dựng brief có kiểm soát, sửa/gửi/đánh dấu đã gửi, audit |
| Bài đăng `mcnt` | Board 6 trạng thái, brief/caption/link bài | Tạo/sửa/giao/nộp/chuyển bước; không cho tự đánh dấu đã duyệt |
| Tuân thủ `mcp` | Checklist, vấn đề, trạng thái và người/thời điểm đã kiểm tra | Gửi kiểm tra/so rule, sửa lỗi, phê duyệt/ngoại lệ theo quyền |
| Lịch `mpost`, `mcal` | Lịch tháng, lọc theo chiến dịch, trùng giờ cùng nền tảng, mốc | Sửa lịch/kéo thả/lọc theo KOC, thông báo thay đổi |
| Kết quả `mres` | Thực tế, mục tiêu kế hoạch, chênh lệch, ROAS và kỳ/nguồn đo | Nhập/chỉnh số liệu có nguồn, so dự báo AI thật, đóng chiến dịch |
| Số liệu KOC `mperf` | Quan sát mới nhất/KOC và lịch sử lần nhập, không cộng trùng snapshot | Nhập/sửa/xác minh số liệu thật |
| Đánh giá `mrv` | Điểm chất lượng/ghi chú đã lưu và tình trạng số liệu | Ba tiêu chí nội dung/đúng hạn/giao tiếp, quyết định hợp tác lại, đồng bộ CRM; schema cần bổ sung |
| Báo cáo `mrep` | 4 loại CSV, xem trước; tuân thủ cấu hình cho xuất | Báo cáo tuần, bản in/PDF, biểu đồ/phễu/xếp hạng và nhận định đủ dữ liệu |
| Bộ nhớ `mmem` | Ngành, bật/tắt hiện tại, số chiến dịch, ROAS/phí, kinh nghiệm đã lưu | So chuẩn với brief; tổng hợp có nguồn, refresh và quyền xóa/bật/tắt |
| Tài khoản `acct` | Thông tin tài khoản/doanh nghiệp và phiên hiện tại | Đổi mật khẩu, MFA và quản lý phiên thật; không mô phỏng xác thực bảo mật |

## Thứ tự triển khai tiếp

1. Chạy migration `006`, nghiệm thu luồng Chiến dịch không cần KOC bằng demo. Xem [CAMPAIGN_WORKFLOWS.md](CAMPAIGN_WORKFLOWS.md). Phần ghi mới đã kiểm thử trên PostgreSQL tạm, chưa tự áp dụng migration lên Supabase thật.
2. Khi có dữ liệu KOC thật: Shortlist/CRM, gửi duyệt thực tế, thay/duyệt từng KOC và so chuẩn. Các thay đổi nhiều bảng tiếp tục dùng transaction/RPC.
3. Đàm phán, hợp đồng, brief, nội dung/tuân thủ, lịch và thanh toán.
4. Nhập số liệu có nguồn, đánh giá, báo cáo và bộ nhớ. Chốt schema cho đánh giá ba tiêu chí trước khi làm lưu.
5. Nối AI thật khi có dữ liệu/mô hình. Không hiển thị rule hoặc số giả thành dự báo AI.

Không seed KOC, audience, score, chỉ số đo hay AI output giả vào Supabase. Fixtures trong `apps/backend/tests/marketing_fixtures.py` chỉ chạy ở server kiểm thử tách biệt, không được đưa vào pipeline training.
