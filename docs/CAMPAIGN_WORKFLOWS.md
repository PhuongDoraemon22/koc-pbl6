# Nghiệp vụ chiến dịch

> Tài liệu nền của migration `006`. Các bổ sung `008` và lần rà soát `010` được cập nhật tại [CAMPAIGN_PARITY.md](CAMPAIGN_PARITY.md) và [WEB_PARITY.md](WEB_PARITY.md). Không chạy lại `006` sau các migration bổ sung.

## Bật trên Supabase

1. Nếu đã chạy `001`, `003`, `004`, chỉ chạy thêm **`database/supabase/006_campaign_workflows.sql`** trong SQL Editor.
2. Không cần chạy lại `005` hay tạo lại tài khoản. Migration không seed KOC, mô hình hoặc kết quả đo và không sửa dữ liệu mẫu hiện có.
3. Mở `http://127.0.0.1:8000/app`, đăng nhập Marketing, chọn **Chiến dịch → Bảng điều khiển**. Chọn chiến dịch do tài khoản đó phụ trách để thao tác.
4. Quản lý Marketing và Quản trị doanh nghiệp dùng **Duyệt chiến dịch & ngân sách** trong không gian của mình. Admin hệ thống không được thay doanh nghiệp duyệt ngân sách.

Migration có thể chạy lại. Không chạy `002_seed_demo.sql`. Không đưa dữ liệu demo hoặc fixtures kiểm thử vào pipeline training.

## Các thao tác đã nối FE/BE

| Mục | Nghiệp vụ |
| --- | --- |
| Danh mục | KPI toàn doanh nghiệp, tìm/lọc/phân trang, thẻ/bảng/board/Gantt; lịch Gantt theo trang đang xem, mở chiến dịch để đổi lịch |
| Tạo/sửa | Wizard 5 bước, mẫu, nhân bản cấu hình, lưu bản nháp có kiểm tra phiên bản |
| Bảng điều khiển | Vòng đời; tổng quan; tạo/sửa/xóa/hoàn thành mốc và công việc; giao công việc cho người đang hoạt động trong doanh nghiệp |
| Ngân sách | Cam kết, đã thanh toán, dự phòng, chi phí khác; thêm/xóa chi phí trong hạn mức; không cộng thanh toán KOC lần nữa vào cam kết |
| Mục tiêu | Sửa KPI lượt xem/tương tác/ER/đơn hàng/nội dung/doanh thu và brief; phân biệt mục tiêu với số đo thực tế |
| Ghi chú | Thêm, xem tác giả/ngày và xóa ghi chú của mình; văn bản được escape |
| Sẵn sàng | 8 điều kiện tự động lấy dữ liệu thật; 4 xác nhận thủ công được lưu; lịch sử thao tác |
| Kịch bản | Tạo/sửa/nhân bản/xóa/chọn phương án, phân bổ KOC/quảng cáo/còn lại, nhu cầu nhóm lớn/vừa/micro, nền tảng/định dạng, so sánh phương án và khả năng đáp ứng của shortlist |
| Hồ sơ | Xem trước, snapshot bất biến, gửi/rút/gửi lại, duyệt cấp 1/cấp cao, yêu cầu sửa/từ chối, SLA và nhắc quá hạn; phát hiện kế hoạch khác bản đã duyệt |
| Ngân sách bổ sung | Tạo/rút đề nghị, nhận phản hồi/đánh dấu đã xem; người duyệt quyết định; tổng và dự phòng chỉ đổi trong transaction duyệt |
| Điều kiện | Người duyệt thêm/sửa người phụ trách/hạn/nội dung; Marketing báo đáp ứng; người duyệt xác nhận hoặc mở lại |
| Trao đổi | Người duyệt đặt câu hỏi trên hồ sơ đang chờ; Marketing trả lời; thông báo trong ứng dụng |

Mở trang chỉ đọc dữ liệu. Thay đổi chỉ được lưu sau xác nhận; checkbox chuẩn bị/hoàn thành công việc lưu trực tiếp. Thông báo là **trong ứng dụng**, không phải email/SMS. Nhắc SLA là thao tác thủ công có giới hạn 24 giờ, chưa có cron gửi tự động.

## Quy tắc và phạm vi

- Marketing sửa nghiệp vụ của chiến dịch mình phụ trách. Người được giao điều kiện có thể báo cáo điều kiện đó dù không là chủ chiến dịch. Ghi chú chỉ tác giả được xóa.
- Kế hoạch chỉ sửa trước gửi duyệt. Hồ sơ đang chờ phải rút trước khi điều chỉnh. Chiến dịch đã duyệt có thể quay về Lập kế hoạch để điều chỉnh và gửi lại; không tự giữ hiệu lực triển khai của bản cũ.
- Bổ sung ngân sách làm tăng tổng. Chuyển dự phòng làm giảm dự phòng, **không tăng tổng**. Tỷ lệ kế hoạch cũ được giữ; phần dự phòng đã phân bổ được theo dõi riêng. Nếu phân bổ lại từ wizard, khoản điều chỉnh phân bổ được đặt lại.
- Gửi duyệt cần ít nhất một KOC chính có giá chốt, cam kết đúng hạn mức và lý do giữ hồ sơ rủi ro. Triển khai cần đủ 8 kiểm tra tự động, 4 xác nhận chuẩn bị, các điều kiện được xác nhận và snapshot vẫn khớp.
- Duyệt cấp 1: Quản lý Marketing; vượt ngưỡng thì chuyển Quản trị doanh nghiệp. Ủy quyền cấp 1 có sẵn chỉ hiệu lực khi đúng doanh nghiệp/cấp, còn hạn và người ủy quyền đang hoạt động. Không có API tự cấp ủy quyền trong module này.
- Chưa triển khai thêm/thay KOC, quyết định một phần theo từng KOC, đàm phán/hợp đồng/thanh toán, nhập số đo hoặc AI. Các phần này thuộc module KOC/hợp tác/kết quả và đang chờ dữ liệu thật theo yêu cầu. Không điền số dự báo giả để làm đủ giao diện.
- Chuyển sang Hoàn thành cần nội dung đã đăng; Đã phân tích cần số liệu có nguồn; Đóng cần hết điều kiện/ngân sách/thanh toán đang chờ. Chưa có dữ liệu phụ thuộc thì không thể tự vượt bước.
- Lịch sử giao diện hiển thị 100 thao tác gần nhất; audit và biên nhận thao tác trong database vẫn được giữ. Danh mục tổng hợp hiện nạp toàn bộ thông tin tóm tắt của tenant, phù hợp quy mô PBL; khi vận hành lớn cần phân trang timeline ở server.

## Mã nguồn

- `apps/backend/app/modules/studio/campaigns.py`: schema/whitelist lệnh, service và lỗi tiếng Việt.
- `database/supabase/006_campaign_workflows.sql`: transaction, kiểm tra quyền/trạng thái, snapshot, audit, thông báo.
- `apps/web/static/js/marketing/campaign-actions.js`: biểu mẫu, gửi lệnh, bảo vệ nội dung chưa lưu và thử lại.
- `campaign-views.js`, `campaign-portfolio.js`, `campaign-review.js`: màn chiến dịch, danh mục và phía người duyệt.
- `apps/web/static/css/campaigns.css`: bổ sung theo font/màu/viền/bóng của HTML gốc.

API dùng JWT của người gọi, không dùng service key:

```text
GET  /api/v1/studio/portfolio
GET  /api/v1/studio/campaigns/{uuid}/workflow
POST /api/v1/studio/campaigns/{uuid}/commands
```

Lệnh POST cần CSRF, `action`, UUID `request_id`, `expected_updated_at`, `payload` đúng schema. Database lấy tác giả từ `auth.uid()`, khóa hàng chiến dịch, kiểm tra lại tenant/role/trạng thái và phiên bản. Biên nhận cùng UUID/nội dung cho phép thử lại sau mất mạng mà không tạo trùng. UUID dùng cho nội dung khác bị từ chối. Lỗi 409 giữ phần nhập; chỉ bỏ khi người dùng xác nhận tải bản mới.

Các bảng workflow không cho authenticated ghi trực tiếp qua PostgREST; chỉ RPC có kiểm tra mới được ghi. Trigger bảo vệ đường tạo/sửa bản nháp cũ để không tự gán trạng thái đã duyệt. Đây không phải tuyên bố toàn bộ các module còn lại đã được audit bảo mật.

## Kiểm thử

Phần đầu trang dùng tên chiến dịch thực, menu **Đổi chiến dịch**, menu **Thao tác** (sửa bản nháp khi có quyền, nhân bản, tạo mới), và nhóm **Phê duyệt** cho ba màn hồ sơ/ngân sách/trao đổi. Lộ trình đầy đủ mở bằng **Xem lộ trình chiến dịch**; các bước chuyển ngược vẫn nằm trong **Đổi giai đoạn**. Chỉ thay cách trình bày, không đổi quy tắc chuyển trạng thái hoặc đường dẫn cũ. `python -m apps.backend.scripts.campaign_layout_qa` kiểm tra sáu độ rộng, menu không tràn, Escape/focus, các màn và thao tác còn đủ. Ảnh: `test-results/campaign-clean-header-*.png`.

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests -q
node apps/backend/scripts/campaign_sql_qa.mjs
.\.venv\Scripts\python.exe -m apps.backend.scripts.campaign_workflow_qa
```

SQL/browser QA cần PGlite và pgcrypto ở `.local/frontend-tools/node_modules` theo bộ công cụ QA hiện tại. Có thể chuẩn bị bằng `npm install --prefix .local/frontend-tools @electric-sql/pglite`. Browser dùng Edge headless và Python Playwright.

Browser QA đi qua FastAPI và **RPC PostgreSQL thật trong bộ nhớ**, không dùng Supabase thật. Kiểm tra cả lưu bền qua tải lại, phân quyền, CSRF, chặn thiếu KOC, chống trùng khi mất phản hồi, xung đột giữ biểu mẫu, duyệt ngân sách, điều kiện và bố cục desktop/mobile. Ảnh ở `test-results/campaign-*.png`.
