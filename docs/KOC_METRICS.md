# Bộ Tính Chỉ Số KOC

Giải thích theo nghiệp vụ/model nằm ở [AI trong KOC.AI và chỉ số đánh giá KOC](AI_FUNCTIONS_AND_KOC_SCORES.md). Panel **Phân tích AI** mới dùng API `/api/v1/ai/kocs/{id}/analyze` để tổng hợp ngành/cảm xúc/PP/CES trên mẫu, phân biệt với bộ số học nền ở tài liệu này. Cách cài registry/encoder/model ở [AI_IMPLEMENTATION.md](AI_IMPLEMENTATION.md); PF/Fit vẫn giữ thiếu khi chưa có model ER/đủ yếu tố.

Đối chiếu SRS KOC.AI Studio v0.1 ngày 19/10/2026, mục 5.1-5.7 và 5.12. Theo quyết định của team: **giữ nguyên luồng duyệt hiện tại**, gồm duyệt cấp 1, duyệt cấp cao, ngân sách, ủy quyền, trạng thái và lịch sử. Không sửa prototype hoặc seed dữ liệu KOC.

## Cài Đặt

Migration `013` và phần nối nguồn `028` đã có trong môi trường. Migration `030_koc_metrics_history_fallback.sql` đã được áp dụng trên Supabase: chọn ER3 90 ngày nếu có ít nhất 10 bài hợp lệ; nếu không, lấy tối đa 20 bài có nguồn mới nhất trong lịch sử và đánh dấu fallback. Truy vấn sau áp dụng xác nhận 366/366 hồ sơ có ER3, trong đó 340 dùng lịch sử.

Mở hồ sơ KOC tại `/app#/kocs/discover`. API `GET /api/v1/studio/kocs/{id}/metrics?campaign_id={uuid}` trả kết quả cùng phiên bản công thức và thời điểm tính. ER3 công khai được tách khỏi ER4 theo SRS vì nền tảng thường không cung cấp saves.

## Công Thức

Logic tập trung ở `apps/backend/app/modules/metrics.py`; frontend chỉ hiển thị kết quả:

```text
ER_v = (likes + comments + shares + saves) / views
ER_KOC = median(ER_v), hiển thị nhân 100 thành %
ER_public = (likes + comments + shares) / views, trung vị hiển thị riêng trên hồ sơ/map
A_v = (3*shares + 2*comments + likes) / views
X_v = min(10, views / followers)
AF_raw = median(A_v) * (1 + ln(1 + median(X_v)))
AF = PR(AF_raw)
PP = 100 * (0.50*Sim + 0.30*Cons + 0.20*Sent)
CES = 100 * (0.35*Q + 0.25*Scmt + 0.20*(1-DR) + 0.20*Act)
PF = PR(ER dự đoán của brief) [chưa có model, chưa tính]
Fit = w_AF*AF + w_PP*PP + w_CES*CES + w_PF*PF
Contrib_f = w_f * (score_f - mean_f)
```

`Q = PR(ER_KOC)/100`; `Scmt = (positive-negative+1)/2`; `Act = min(1, số bài trong 90 ngày/12)`. Tính PP nhận Sim cắt về 0-1, Cons và Sent phải có dữ liệu thật trong 0-1. Hàm số học không tự tạo embedding, phân loại ngành, cảm xúc hay xác suất dự đoán. Contrib là chênh lệch có trọng số với trung bình nhóm, **không phải SHAP**.

| Mục tiêu | AF | PP | CES | PF |
| --- | ---: | ---: | ---: | ---: |
| Cân bằng | 30% | 25% | 25% | 20% |
| Nhận biết | 40% | 15% | 20% | 25% |
| Cân nhắc | 15% | 30% | 35% | 20% |
| Chuyển đổi | 15% | 20% | 20% | 45% |
| Duy trì | 10% | 40% | 25% | 25% |

Mục tiêu lấy từ chiến dịch đang chọn. Các nhãn cũ rõ nghĩa như Tăng nhận diện/Tăng chuyển đổi/Tăng doanh số được ánh xạ; nhãn chưa có quy định như Tăng tương tác dùng Cân bằng và trả `goal_fallback=true`. Không tự sửa mục tiêu chiến dịch. Trọng số và ngưỡng là giá trị khởi tạo, chưa hiệu chỉnh.

## Quy Ước Dữ Liệu

- `koc_post_observations` lưu nguồn KOC công khai/được phép chia sẻ, không đưa kết quả riêng của doanh nghiệp vào kho chung. Mỗi hàng là snapshot một bài, không phải một khoản tương tác để cộng dồn.
- Trường: `koc_id`, `post_key`, `published_at`, `observed_at`, `views`, `likes`, `comments`, `shares`, `saves`, `followers_at_post`, `source`, `source_url`, `schema_version`, `is_demo`. Hai thời điểm phải có múi giờ; `observed_at >= published_at`; nguồn bắt buộc. `post_key` là mã bài ổn định của nền tảng, không dùng mã mới mỗi lần đo.
- Từ `015` đã có [màn Admin nhập JSON Apify](KOC_DATA_IMPORT.md) qua RPC dùng JWT người dùng, có kiểm tra/xem trước/xác nhận; không cấp service-role cho frontend. Bộ thu thập phía backend nếu triển khai riêng có thể dùng quyền SELECT/INSERT bảng nguồn, không UPDATE/DELETE. SQL Editor có quyền quản trị nên team vẫn phải kiểm soát nguồn nhập.
- Các số đếm chưa biết để `NULL`; nền tảng không cung cấp saves thì không được điền 0 để đủ ER4 theo SRS. ER công khai ER3 và AF vẫn tính được khi có likes/comments/shares cùng views/followers hợp lệ.
- Lấy snapshot mới nhất không vượt thời điểm tính cho từng bài; chọn tối đa 20 bài mới nhất trong cửa sổ 90 ngày nếu có ít nhất 10 bài ER3 hợp lệ. Nếu ít hơn 10, dùng tối đa 20 bài mới nhất trong lịch sử và gắn cờ fallback. Bài views=0 không tham gia ER/AF; không lấy trung bình cộng ER, không cộng lại các snapshot. Hoạt động gần đây vẫn tính riêng theo 90 ngày.
- AF ưu tiên followers thực có tại bài; nếu không có thì dùng followers trong hồ sơ hiện tại, không hồi dựng lịch sử. Có số followers=0 thì không tự thay bằng số khác. API hiện tính ở thời điểm hiện tại, chưa hỗ trợ replay điểm quá khứ.
- Cohort cùng ngành, bậc followers và nền tảng để không trộn cách đo giữa nền tảng. Bốn bậc: dưới 10K, từ 10K đến dưới 100K, từ 100K đến dưới 500K, từ 500K. Ngành ưu tiên kế hoạch chiến dịch, thương hiệu, rồi ngành đầu tiên của KOC; ngành không khớp KOC thì không tạo cohort thay thế.
- Quy ước kỹ thuật bổ sung vì SRS chưa định nghĩa cụ thể PR: midrank `100*(số nhỏ hơn + 0.5*số bằng)/n`, tối thiểu hai hồ sơ có giá trị. Điểm bằng nhau có cùng phân vị; hai hồ sơ không phải bằng chứng kết quả đáng tin cậy. API trả số mẫu và cờ ít lịch sử để không giấu độ thiếu dữ liệu.
- Profile/observation đánh dấu `is_demo` không tham gia tính. Dữ liệu kiểm thử tổng hợp chỉ tạo trong PostgreSQL RAM, không ghi Supabase và không train.
- Dữ liệu Apify nhập từ `015` mặc định `exclude_from_ai_training=true`. Cờ này không cấm tính công thức số học trên nguồn đủ đầu vào, nhưng chưa cho phép dùng để train. Thu được 20 bài không đồng nghĩa đầy đủ 90 ngày; cần kiểm tra độ bao phủ trước khi diễn giải Act hay chuẩn bị dataset.
- Phí/ngân sách tách khỏi Fit: trên 25% cảnh báo, trên 40% là tín hiệu loại khỏi **đề xuất mặc định** sau này. Hiện chỉ hiển thị tín hiệu; không chặn shortlist thủ công hoặc sửa điều kiện duyệt hiện hành.

## Phần Chưa Bật

Hồ sơ hiển thị ER công khai ER3, ER4 theo SRS khi có saves, AF thô và AF chuẩn hóa khi có nguồn/cohort. Luồng AI phân tích có thể tính PP/CES từ nội dung và bình luận quan sát được; PF và Fit vẫn thiếu nếu chưa có kết quả chiến dịch/đủ yếu tố. Không dùng điểm cũ `au/co/pf/bu` hoặc giảm trọng số khi thiếu yếu tố.

ER ở thẻ khám phá, bộ lọc ER, bản đồ giá và bảng nguồn là ER3 có nguồn, tính trung vị từ bài công khai. Panel chỉ số ghi rõ ER công khai và ER4 theo SRS ở hai dòng riêng; thiếu saves không làm ER công khai bị mất. Ba nhóm tầm cỡ lập phương án cũ được giữ; không đồng nhất chúng với bốn cohort chuẩn hóa điểm.

`business_metrics()` bổ sung công thức CTR/CVR/CPV/CPE/ROAS/ROI thuần số học, tiền phải cùng đơn vị. Từ migration `014`, [form/import/báo cáo chiến dịch](BUSINESS_COMPLETION.md) đã dùng các trường này cho bản đo nghiệp vụ, vẫn tách khỏi kho bài đăng. Thiếu đơn hàng hoặc doanh thu quy được thì không tự suy diễn để tính CVR/ROAS/ROI.

Từ `016` có [quét TikTok từ username qua Apify](KOC_SCANS.md), mặc định tắt và cần xác nhận chi phí. Chưa nhập bình luận, train/inference, tự sinh phương án hoặc ghi prediction/model version. Nguồn được khai báo không đồng nghĩa đã được xác minh. Khi triển khai AI cần quản lý quyền sử dụng, Cons theo 12 tháng, follower history và nhãn cảm xúc, không chỉ các bài 90 ngày này.

## Kiểm Thử

`test_koc_metrics.py` kiểm tra ví dụ ER 7,8%, AF và Fit 89,15; trung vị, dữ liệu thiếu/0, thời điểm, trùng snapshot, 20 bài, cohort, trọng số, đóng góp và công thức kinh doanh. `operations_postgres.mjs` kiểm tra migration chạy lại, cohort/nguồn, tenant/campaign, cấm ghi client và giữ nguyên định nghĩa các hàm nghiệp vụ. Browser QA kiểm tra panel thật qua API/RPC trên desktop/390/320.
