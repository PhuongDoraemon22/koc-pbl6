# KOC Theo HTML Gốc

Cập nhật công thức theo SRS v0.1: xem [Bộ tính chỉ số KOC](KOC_METRICS.md) và migration `013_koc_metrics.sql`. Giữ nguyên luồng duyệt cũ. Phần dưới mô tả nghiệp vụ thủ công của `012`; ER nguồn và ba nhóm lập phương án cũ không phải ER trung vị/bốn cohort chuẩn hóa mới.

Đối chiếu phần cuối của `mkam`, `mkoc`, `mshort`, `mrel` và các bản mở rộng v12-v15 trong HTML gốc. Giữ Studio ngang, tiếng Việt, pastel, viền và bóng đậm. Không seed KOC hoặc dùng công thức giả của prototype.

## Cài Đặt

Đã chạy tới `011`: chạy **`database/supabase/012_koc_workspace.sql`** trong Supabase SQL Editor rồi tải lại `/app#/kocs/discover`. Không chạy lại seed, `006`, `007` hoặc `008` sau các migration mới. `012` có thể chạy lại; không xóa quan hệ/ghi chú cũ và không tự tạo lịch sử liên hệ trong quá khứ. Chưa áp dụng lên Supabase thật.

## Đã Bổ Sung

| Bản gốc | Web hiện tại |
| --- | --- |
| Khám phá KOC theo chiến dịch | Chọn chiến dịch và dùng kho thật; thẻ/bảng, phân trang, tìm tên/tài khoản/thẻ, lọc nhiều nền tảng/ngành/tầm cỡ, khu vực, giọng điệu, phí, ER, giới tính/tuổi khán giả, lịch sử hợp tác và cảnh báo nghiệp vụ đang mở |
| Thống kê kết quả | Tổng KOC, phí và ER trung bình, số hồ sơ có giá trị và cảnh báo tính trên toàn bộ kết quả khớp, không chỉ trang 12 dòng. Phí chưa biết không tính là miễn phí |
| Bộ lọc đang áp dụng và đã lưu | Chip gỡ từng điều kiện, xóa toàn bộ, lưu/áp dụng/xóa theo tài khoản. Bộ lọc cũ dạng một nền tảng/ngành được đổi sang dạng nhiều lựa chọn; không áp dụng điểm AI cũ |
| Thẻ KOC và thao tác nhanh | Nhãn nền tảng/ngành/tầm cỡ, số liệu nguồn, theo dõi/bỏ theo dõi, ẩn/khôi phục, hồ sơ, so sánh, shortlist, CRM, ghi chú cá nhân. Avatar dùng URL ảnh thật nếu có; thiếu ảnh dùng chữ cái, không gán ảnh người khác |
| Chọn nhiều KOC | Tối đa 50 hồ sơ qua các trang; theo dõi, ẩn/khôi phục, thêm vào nhóm shortlist trong một giao dịch. So sánh tối đa ba KOC, không tự lấy ba người đầu khi chọn quá nhiều |
| Bản đồ giá và tương tác | Biểu đồ phí tham khảo/ER từ các hồ sơ trên trang; bấm hoặc dùng bàn phím mở hồ sơ. Thiếu một trong hai giá trị thì không vẽ điểm thay thế |
| Hồ sơ đầy đủ | Tab Tổng quan, Khán giả, Nội dung & hiệu quả, Rủi ro & nguồn, Lịch sử. Tỷ lệ nguồn hiển thị bằng biểu đồ; lịch sử hợp tác, kết quả có nguồn và sự kiện CRM chỉ thuộc doanh nghiệp đang đăng nhập. Không đổ JSON thô làm nội dung chính |
| So sánh | Ma trận hồ sơ, nền tảng, tầm cỡ, người theo dõi, ER, phí, khu vực, ngành, giọng điệu, tỷ lệ khán giả có dữ liệu; bỏ riêng từng người. Không gọi phí thấp hoặc ER cao là phù hợp nhất |
| Shortlist nâng cao | Ba nhóm chính/dự phòng/cần theo dõi, sức khỏe shortlist, cơ cấu nhóm, ngân sách tham khảo/cam kết, khán giả trung bình. Nút đổi nhóm hoặc kéo thả mở form xác nhận và ghi lý do trước khi lưu; gỡ dùng quy tắc nghiệp vụ cũ |
| Thay dự phòng và đưa vào CRM | Chọn thủ công cặp chính/dự phòng, đổi trong cùng giao dịch; nếu có hợp đồng/khoản chi bị khóa thì cả thao tác bị từ chối. Chuyển nhóm chính sang tiếp cận không hạ giai đoạn quan hệ đã tiến xa hơn |
| CRM | Bảng giai đoạn, danh sách, phễu; tìm tên, lọc phụ trách/đến hạn; giao Marketing đang hoạt động trong doanh nghiệp, sức khỏe 1-5 do người dùng nhập, ghi chú, lịch hẹn. Kéo thả hoặc tiến/lùi giai đoạn có BE; không tự tăng điểm quan hệ |
| Lịch sử liên hệ | Ghi nhận nội dung trao đổi và lịch hẹn tiếp; thời điểm liên hệ thật lấy lúc gửi lệnh. Chuyển giai đoạn không tự tạo một lần liên hệ giả. Lịch sử ghi rõ người thao tác, retry không nhân đôi |

Theo dõi/ẩn/ghi chú cá nhân không tự tạo quan hệ chung của doanh nghiệp. CRM và ghi chú quan hệ là dữ liệu dùng chung trong doanh nghiệp, tách khỏi ghi chú cá nhân.

## Định Dạng Nguồn

Giữ các cột KOC có sẵn, không thêm trường dự đoán mới. Team nhập dữ liệu thật theo hợp đồng sau:

| Vị trí | Nội dung |
| --- | --- |
| `metadata.avatar_url` | URL HTTPS ảnh thật; không chứa tài khoản/mật khẩu trong URL |
| `metadata.tone`, `metadata.tags` | Giọng điệu dạng chuỗi; thẻ dạng mảng chuỗi |
| `metadata.source`, `source_url`, `measured_from`, `measured_to` | Nguồn và kỳ dữ liệu, nếu có. UI không tự xác minh nguồn |
| `audience.gender` | Object `female`, `male`, `other`: tỷ lệ dạng số 0-100 |
| `audience.age` | Object với khóa `13-17`, `18-24`, `25-34`, `35+`: tỷ lệ dạng số 0-100 |
| `audience.regions`, `interests`, `activity` | Object tên khu vực/sở thích/giờ → tỷ lệ dạng số 0-100 |
| `audience.follower_quality` | Phân loại từ nguồn đã có, không do web suy ra. Thiếu thì không hiển thị tỷ lệ giả |
| `content_stats.posts` | Mảng bài có `title`, `url`, `thumbnail_url`, `published_at`, `views`, `engagements`; chỉ hiển thị dữ liệu đã nhập |

Không suy ra nữ từ phần nam bị thiếu, tuổi từ ngành hàng, giờ hoạt động từ nền tảng, hay “người theo dõi thật” từ ER. Bộ lọc nữ từ 70%, nam từ 60%, tuổi từ 35% chỉ xét con số có trong nguồn; hồ sơ thiếu tỷ lệ không vượt qua bộ lọc. Chỉ trung bình các giá trị đã biết, có số hồ sơ và không loại trùng khán giả.

Cảnh báo mở trong khám phá lấy từ `brand_safety_flags` thuộc doanh nghiệp, gồm cảnh báo gắn KOC hoặc nội dung của KOC. Không coi không có cảnh báo đã ghi nhận là bằng chứng KOC an toàn. Sức khỏe shortlist là quy tắc chuẩn bị, không thay checklist và quy trình duyệt.

## AI Để Sau

Nguồn hồ sơ thật có thể nhập qua [Admin → Kho dữ liệu KOC](KOC_DATA_IMPORT.md), migration `015` sau `014`: JSON Apify, xem trước/xác nhận, bio và bài đăng. Chưa tự thu thập mạng xã hội; thiếu followers/chỉ số vẫn giữ chưa có, không sinh AI hoặc đưa thẳng vào training.

Chưa bật hiểu yêu cầu bằng ngôn ngữ tự nhiên, fit score/tin cậy, đội hình tự đề xuất, gợi ý thay thế/tương tự, radar điểm AI, dự báo tiếp cận hay độ khớp khán giả suy diễn. Cặp thay thế hiện do người dùng chọn. Không dùng các hệ số, audience hay tỷ lệ tăng trưởng giả trong prototype.

Kho KOC trống thì hiện trạng thái rỗng. Nghiệp vụ thủ công không cần model đã train nhưng phải có hồ sơ thật để chọn người; migration không bổ sung hồ sơ thay thế.

## Quyền Và Kiểm Thử

FastAPI kiểm tra Auth/CSRF/schema; RPC tự xác thực JWT, role, tenant, chủ chiến dịch, giai đoạn, version và request ID. Thao tác nhiều người là một transaction. Đổi nhóm và thay dự phòng gọi lại quy tắc hợp đồng/thanh toán/ngân sách hiện có, không bypass bằng kéo thả.

CRM kiểm tra cả version workspace và version quan hệ, kể cả quan hệ vừa đổi từ shortlist hoặc module cũ. Form giữ nội dung khi lỗi, có xác nhận trước khi bỏ bản nháp/tải bản mới; lệnh cùng nội dung thử lại dùng cùng request ID. Không cấp quyền ghi trực tiếp bảng lịch sử hoặc receipt cho client.

`test_koc_workspace.py`, `koc_model.mjs`, `operations_postgres.mjs` kiểm tra bộ lọc, số thiếu/0, schema, tenant/role, version/retry, lịch sử và rollback hàng loạt. Chạy UI bằng:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_workspace_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.operations_qa
```

Các script tạo PostgreSQL trong RAM và server tạm, không ghi Supabase thật. `marketing_workbench_qa` là lệnh tổng hợp gọi QA chiến dịch, KOC và bốn vai trò, thay script mock cũ. Ảnh nằm trong `test-results/koc-*.png`.

Giới hạn: tab hồ sơ đọc tối đa 100 sự kiện, 100 bản đo và 100 cảnh báo, có tổng sự kiện; nội dung từ hồ sơ tối đa 20 bài. Chưa tích hợp tự thu thập mạng xã hội/xác minh nguồn, đồng bộ email/Zalo hay lịch sử giao tiếp ngoài ứng dụng. Giao diện và nghiệp vụ SQL được kiểm thử cục bộ; cần nghiệm thu dữ liệu nguồn trên Supabase sau khi chạy `012`.
