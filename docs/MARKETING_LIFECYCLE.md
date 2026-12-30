# Vòng đời Marketing — 15/12/2026

Đã nối các kết quả AI vào thao tác nghiệp vụ và kiểm thử một chiến dịch đi từ bản nháp đến đóng. Không cần migration mới ngoài các file hiện có đến `021`. Hai model ngành/cảm xúc đang active trên Supabase được train trên Google Colab; xem [trạng thái model](AI_DELIVERY_STATUS.md).

## Luồng sử dụng

```mermaid
flowchart LR
  A[Tạo chiến dịch và brief] --> B[Tìm KOC bằng AI]
  B --> C[Xác nhận shortlist và chốt phí]
  C --> D[Lập, lưu và chọn kịch bản]
  D --> E[Gửi hồ sơ và duyệt theo ngưỡng]
  E --> F[Hợp đồng, brief và điều kiện triển khai]
  F --> G[Kiểm tra, duyệt và ghi nhận bài đăng]
  G --> H[Nhập số đo có nguồn và đánh giá KOC]
  H --> I[Quyết toán và đóng chiến dịch]
  I --> J[Báo cáo, CRM và bộ nhớ doanh nghiệp]
```

| Chặng | Thao tác trên giao diện | Điều kiện chính |
| --- | --- | --- |
| Kế hoạch | Tạo chiến dịch, ghi brief/mục tiêu/ngân sách, mở Kịch bản | Bản nháp thuộc Marketing phụ trách; lưu có kiểm tra phiên bản |
| Tìm và chọn KOC | Khám phá → Tìm theo brief → Thêm shortlist | Xem KOC và nguồn; xác nhận nhóm/ghi chú; hồ sơ đã có được giữ nguyên, không tự chuyển nhóm |
| Đội hình | Kịch bản → Gợi ý đội hình → Đưa đội hình vào shortlist | Một lệnh bulk nguyên tử; mặc định nhóm dự phòng; giá tham chiếu không được đổi thành giá chốt |
| Kịch bản | Gợi ý đội hình → Dùng cho kịch bản đang sửa | Điền bản nháp theo nhóm người theo dõi, phí tham chiếu có nguồn; kiểm tra chi phí sản xuất, lưu rồi chọn gửi duyệt |
| Đàm phán | Hợp tác → Đàm phán | Mẫu lời mời có thể xem/sao chép; ghi nhận offer và chốt phí theo trao đổi thực tế |
| Phê duyệt | Lên kế hoạch → Hồ sơ duyệt | Marketing gửi; Quản lý Marketing duyệt cấp một; Quản trị doanh nghiệp duyệt cấp cao khi vượt ngưỡng. Không tự duyệt |
| Hợp đồng/brief | Ghi nhận hợp đồng đã ký, giao brief | Có tệp/quyền nội dung; Nội dung → Gợi ý khung brief → Tạo bản nháp → kiểm tra và xác nhận lưu |
| Nội dung | Chỉnh caption, nộp kiểm tra, kiểm tra tuân thủ, người duyệt quyết định | AI chỉ gợi ý; không tự đổi sang đã duyệt. Marketing ghi nhận link đã đăng khi chiến dịch đủ điều kiện |
| Lịch | Nội dung → Lịch triển khai → Tháng/Tuần | Chọn ngày, lọc KOC, đi trước/sau theo tuần; bài đã đăng không kéo đổi lịch |
| Kết quả | Nhập thủ công hoặc CSV/XLSX, kỳ đo và nguồn bắt buộc | Giữ riêng chưa biết với số 0; loại kỳ tương lai; không cộng trùng các snapshot; doanh thu có phương thức quy nguồn |
| Đánh giá | Đánh giá nội dung, đúng hạn, giao tiếp và hợp tác lại | Ghi nhận đánh giá theo KOC; cập nhật quan hệ doanh nghiệp |
| Quyết toán/đóng | Thanh toán → xác nhận chi; Bảng điều khiển → Hoàn tất → Đã phân tích → Đóng | Kiểm tra bài đã đăng, kết quả có nguồn, điều kiện/ngân sách/khoản chi còn chờ. Bảng vòng đời đối chiếu thêm tổng đã chi với phí chốt |
| Sau chiến dịch | Kết quả → Báo cáo/Bộ nhớ doanh nghiệp | Mở chiến dịch nguồn; chỉ truy hồi trong doanh nghiệp hiện tại; không xem dữ liệu demo là kết quả kinh doanh thật |

Chi tiết chiến dịch và Tổng hợp kết quả có bảng **tám chặng** với đường mở việc tiếp theo. Đây là tiến độ hồ sơ đang có; kiểm tra sẵn sàng và quyền chuyển giai đoạn do backend/SQL quyết định. Việc tạo bản nháp từ AI không tự gửi brief, hợp đồng hay tin nhắn ra bên ngoài.

## Báo cáo

Kết quả → Báo cáo hiện có mười nhóm xuất CSV/Excel: kết quả, số liệu KOC, hợp đồng, thanh toán, nội dung, đánh giá, **ngân sách, tuân thủ, đàm phán và hồ sơ duyệt**. Báo cáo hợp đồng bổ sung kênh sử dụng và độc quyền; báo cáo duyệt giữ từng quyết định/cấp/người/lý do/thời điểm; tuân thủ giữ checklist và vấn đề. Ngân sách lấy tổng hiện tại và các khoản thực ghi nhận, không cộng đề nghị bị từ chối. Giữ chính sách cấm xuất của doanh nghiệp/nền tảng và chống công thức Excel từ văn bản đầu vào.

## Kiểm chứng

- `node apps/backend/tests/marketing_lifecycle_postgres.mjs`: PostgreSQL tạm, ba KOC fixture, duyệt hai cấp, ba bài đăng, số đo/đánh giá, sáu khoản chi, đóng chiến dịch, dữ liệu xuất hiện trong bộ nhớ. Cả tám chặng hoàn tất; mười hai tình huống chặn quyền/điều kiện, gồm tenant khác, tự duyệt, hoàn tất khi chưa đăng, phân tích khi chưa có kết quả, đóng khi chưa quyết toán và sửa nội dung sau đóng.
- `python -m apps.backend.scripts.ai_runtime_qa`: mười hai kiểm tra browser/API/RPC, bao gồm xác nhận AI → shortlist, AI brief → bản nháp được lưu, đội hình → lưu/chọn kịch bản, bảng vòng đời, mẫu lời mời và lịch tuần. Không lỗi JavaScript trong lượt kiểm tra.
- `node apps/backend/tests/marketing_lifecycle.mjs`: nguồn/kỳ đo hợp lệ, hủy hợp đồng mới nhất, khoản chi chưa duyệt, tuần qua năm mới và escape tên KOC trong mẫu lời mời.
- Test spreadsheet/AI kiểm tra giữ nguồn, số 0, quyền gọi API và chống công thức. Các fixture nghiệp vụ chỉ nằm trong database RAM, không ghi vào Supabase hoặc đưa vào training.
- Sau cập nhật, 31 test Python AI/nghiệp vụ đều qua. Kiểm tra thêm bằng tài khoản Marketing trên ứng dụng nối **Supabase thật**: xem bảng vòng đời ở 1440/390 px, đọc trạng thái hai model Colab, mở lịch tuần và tải năm báo cáo Excel (ngân sách, tuân thủ, đàm phán, duyệt, hợp đồng) đều thành công; không lỗi JavaScript. Chỉ đọc hồ sơ hiện có, không tạo số đo hoặc giao dịch kinh doanh thử trên Supabase.

Báo cáo tái lập nằm ở `test-results/marketing-lifecycle/report.json` và `test-results/ai-runtime-browser/report.json`.

Kết quả kiểm tra thật ở `data/reports/marketing-live-check.json`; ảnh giao diện ở `test-results/marketing-live/`. Các tệp kết quả được giữ local theo `.gitignore`.

## Giới hạn còn phụ thuộc dữ liệu hoặc tích hợp

Vòng đời nghiệp vụ có thể hoàn tất bằng hồ sơ và số đo người dùng xác nhận. Model dự báo ER/PF/Fit chưa đủ dữ liệu tương lai để nghiệm thu; tiếp tục hiển thị lịch sử và trạng thái thiếu dữ liệu. Model ngành/cảm xúc vẫn là pilot. Gửi tin, đăng bài, ký số và chuyển khoản thực tế được thực hiện qua các kênh của doanh nghiệp rồi ghi nhận trong ứng dụng; chưa tích hợp nhà cung cấp bên ngoài.
