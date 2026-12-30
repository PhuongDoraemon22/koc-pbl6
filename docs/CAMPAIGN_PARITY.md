# Rà soát Chiến dịch với HTML gốc

Đối chiếu các định nghĩa cuối của `mcl`, `mnew`, `mcd`, `mplan`, `mpk`, `mbq` và hub v15-v16. Không chỉ so tên menu. Giữ menu Studio ngang, tiếng Việt, font/màu pastel/viền/bóng của bản gốc.

## Bật bản bổ sung

Đã có `008`/`009`: chạy thêm **`database/supabase/010_campaign_parity.sql`** trong SQL Editor rồi tải lại `/app#/campaigns`. Không chạy lại seed hoặc `006`. `010` có thể chạy lại; không tạo KOC, AI output hay số đo mẫu. Chưa tự áp dụng lên Supabase thật.

Lần bổ sung tiếp theo cho **Kịch bản** cần **`011_scenario_workbench.sql`** sau `010`. Xem [đối chiếu Kịch bản và giới hạn AI](SCENARIO_WORKBENCH.md); không chạy lại `008` sau `011`.

## Khoảng thiếu đã xử lý

| Bản gốc | Bổ sung vào web |
| --- | --- |
| Mở chiến dịch để thao tác tại bảng điều khiển | Thẻ/bảng mở thẳng workspace có FE/BE; các URL chi tiết cũ vẫn mở đúng bảng điều khiển, brief/KPI, ngân sách, hồ sơ, shortlist hoặc nội dung. Bỏ màn chi tiết chỉ đọc và tab “Hợp tác chưa triển khai” cũ |
| Nhóm Tất cả/Đang làm/Chờ duyệt/Hoàn thành | Bộ lọc nhóm gửi tới backend, không lọc riêng 12 dòng trên trang hiện tại. Vẫn có lọc trạng thái cụ thể, tên và người phụ trách |
| Thẻ có tiến độ/ngân sách/mức sẵn sàng/nhân bản | Đã thêm; mức sẵn sàng tính cả 8 kiểm tra tự động và 4 chuẩn bị thủ công. Bảng có cam kết + chi phí, sẵn sàng, nền tảng và nhân bản |
| Lịch toàn bộ chiến dịch, vạch hôm nay, đổi lịch | Gantt dùng toàn bộ danh mục phù hợp bộ lọc, không còn giới hạn trang 12 dòng; có vạch hôm nay. Chủ chiến dịch sửa lịch từ nút lịch trên Gantt/bảng, qua form kiểm tra ngày, version và RPC hiện có |
| Bốn mẫu khởi tạo | Ra mắt sản phẩm, Nhận diện, Seeding, Sale mùa lễ; điền mục tiêu, phong cách, ngân sách/tỷ lệ, số KOC dự kiến và nền tảng. Không tự điền số đo hoặc dự báo |
| Số KOC, mục tiêu đơn/ER trong kế hoạch | Đã có trong wizard và bản rà soát, được BE kiểm tra và lưu riêng trong planning/KPI; sao chép cấu hình không mang KOC, hợp đồng hay kết quả cũ sang chiến dịch mới |
| Bản yêu cầu và sức khỏe chiến dịch | Thông tin mục tiêu/sản phẩm/khán giả đủ giới tính-tuổi-khu vực, ngân sách/rủi ro/giai đoạn, vòng mức sẵn sàng, điều kiện duyệt và liên kết xử lý |
| Tiến độ từng KOC, việc tiếp theo | Phí chốt, brief đã gửi, hợp đồng hiện tại, bài đã đăng, các đợt chi, tiến độ 6 chặng và liên kết hành động tiếp theo. Không có KOC thì trạng thái rỗng, không tạo thay thế |
| Thanh ngân sách | KOC khả dụng, cam kết, đã thanh toán, chi phí khác, dự phòng trên tổng ngân sách; không cộng thanh toán KOC thêm lần nữa vào cam kết |
| KPI và tiến độ đạt mục tiêu | Thanh tiến độ lượt xem/tương tác/ER/doanh thu/nội dung, số thực tế và mục tiêu; bản đo có nguồn, kỳ hợp lệ, không ở tương lai. Không lấy tùy tiện dòng nhập gần nhất hoặc thay dữ liệu thiếu bằng 0 |
| Checklist: việc chặn và đi xử lý | Mỗi kiểm tra chưa đạt có liên kết đúng chức năng/chiến dịch; hiển thị điều kiện duyệt còn mở, không coi 100% checklist là đã được duyệt |
| Định hướng chiến lược ở Kịch bản | Sửa mục tiêu/sản phẩm/nền tảng/khán giả/phong cách/số KOC trong giai đoạn chuẩn bị, kiểm tra quyền/version, lưu audit/receipt; không tự thay ngân sách hay tạo dự đoán |
| Quy trình phê duyệt | Sơ đồ Marketing → Quản lý → cấp cao theo ngưỡng → triển khai, lấy SLA/ngưỡng thật; giữ preview/snapshot/gửi-rút/nhắc/hỏi-đáp/ngân sách/điều kiện đã có |

## Sửa kiểm tra BE

- Brief chỉ tính đạt khi đã có nội dung và đã ghi nhận gửi, không chỉ vì tồn tại đoạn text.
- Hợp đồng xét bản hiện tại, không dùng một bản đã ký cũ nếu bản mới đã hủy.
- Tuân thủ xét lần kiểm tra hiện tại của **mọi bài thuộc KOC chính**; một lần đạt cũ hoặc một bài đạt không che được lần thất bại mới/bài khác chưa đạt.
- Kiểm tra này cũng được các RPC chuyển giai đoạn đang có sử dụng, không chỉ đổi màu checklist ở FE.
- Định hướng chỉ Marketing phụ trách sửa trong giai đoạn chuẩn bị. SQL tự xác thực tenant/chủ/role/trạng thái, khóa hàng, kiểm tra version, whitelist payload và request idempotency. Khi đang chờ duyệt/đã triển khai phải quay về quy trình điều chỉnh phù hợp.

## Chưa coi là hoàn tất

- Đơn hàng **mục tiêu** đã có; số đơn **thực tế** chưa có trường đo có nguồn trong schema kết quả hiện tại, nên vẫn ghi “Chưa có”, không suy ra từ doanh thu. Cần mở rộng module nhập kết quả để hoàn thiện chỉ tiêu này.
- Kéo thả lịch/board và thao tác hàng loạt nâng cao chưa bổ sung; hiện có thao tác tương đương bằng form/nút và kiểm tra server.
- Các gợi ý KOC, fit score, mô phỏng hiệu quả/độ tin cậy, tối ưu mix tự động và so chuẩn bằng AI vẫn để cuối. Kịch bản thủ công không được gắn nhãn là dự báo AI.
- Chưa thêm email/SMS/cron nhắc duyệt tự động. Nhắc SLA hiện là thao tác trong ứng dụng như đã ghi ở tài liệu trước.

## Kiểm thử

`test_campaign_parity.py` và `campaign_insights.mjs`: bộ lọc phía server, trường kế hoạch, deep link, chọn bản đo, trạng thái hợp tác hiện tại. `operations_postgres.mjs`: chạy migration mới và replay trên PostgreSQL trong RAM; kiểm tra chiến lược, owner/tenant/role/state, version/retry, giữ ngân sách và metadata, brief gửi, hợp đồng/tuân thủ hiện tại, sẵn sàng.

`python -m apps.backend.scripts.campaign_workflow_qa`: trình duyệt → FastAPI → SQL thật trong RAM; lưu định hướng/lịch, tải lại, đường dẫn cũ, Gantt hơn 12 dòng, nhóm trạng thái, mẫu/nhân bản và các nghiệp vụ đã có. `operations_qa` kiểm tra thêm bốn vai trò. Không ghi fixture vào Supabase thật.
