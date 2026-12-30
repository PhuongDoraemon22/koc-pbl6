# Kiểm tra độ phủ dữ liệu KOC — 26/12/2026

## Phạm vi và cách đo

Đây là ảnh chụp trạng thái Supabase của dự án ngày 26/12/2026, kiểm tra bằng các luồng `manual_koc_directory`, `ai_koc_corpus` và `koc_metric_inputs`. Không coi số 0 hay dữ liệu trống là số đo thật. ER và AF chỉ được tính từ bài có nguồn, thời điểm quan sát hợp lệ và đủ bộ đếm cần thiết.

ER trên trang khám phá dùng trung vị tỷ lệ tương tác từ tối đa 20 bài đã quan sát gần nhất. Khi chưa đủ 10 bài hợp lệ trong 90 ngày, hệ thống dùng lịch sử có nguồn và đánh dấu `history_fallback`; giá trị đó không đại diện riêng cho 90 ngày gần nhất. AF được tính từ lượt xem, thích, bình luận, chia sẻ và lượt theo dõi theo công thức trong `apps/backend/app/modules/metrics.py`.

## Số liệu trực tiếp từ Supabase

| Chỉ số | Kết quả | Diễn giải |
|---|---:|---|
| Hồ sơ KOC hiện có | 366 | Hồ sơ đã tồn tại; không thêm hồ sơ chưa xác minh bằng bài công khai |
| Hồ sơ có lượt theo dõi và thời điểm ghi nhận | 366/366 | Số người theo dõi có nguồn thời điểm ghi nhận |
| Hồ sơ có ER tính được | 366/366 | Có ít nhất một mẫu ER hợp lệ trong lịch sử hoặc 90 ngày |
| ER trung bình của các hồ sơ | 2,80% | Trung bình các ER hồ sơ; không phải ER trung bình của toàn bộ lượt xem |
| Mẫu bài ER hợp lệ cộng trên hồ sơ | 934 | Mẫu được dùng trong tối đa 20 bài mỗi hồ sơ |
| Hồ sơ dùng lịch sử thay cho cửa sổ 90 ngày | 340/366 | Chưa đủ 10 bài hợp lệ trong 90 ngày |
| Hồ sơ có bài hợp lệ trong 90 ngày | 179/366 | Có ít nhất một bài gần đây |
| Hồ sơ có ít nhất 10 bài hợp lệ trong 90 ngày | 26/366 | Đủ ngưỡng 10 bài gần đây |
| Trung vị số mẫu ER mỗi hồ sơ | 1 | Phần lớn hồ sơ vẫn cần thêm bài mới để tăng độ tin cậy |
| Hồ sơ có ít nhất 10 mẫu ER trong cửa sổ đang dùng | 28/366 | Gồm cả hồ sơ dùng lịch sử khi thiếu mẫu gần đây |
| Hồ sơ có ít nhất một mẫu AF 90 ngày | 179/366 | Tính được từ bài có bộ đếm tương tác và follower hợp lệ |
| Hồ sơ có ít nhất 10 mẫu AF 90 ngày | 26/366 | Đủ 10 bài gần đây cho chỉ số AF |
| Mẫu bài AF 90 ngày cộng trên hồ sơ | 691 | Các bài qua điều kiện đầu vào của công thức AF |
| Hồ sơ có caption công khai trong 365 ngày | 365/366 | 1.638 caption hiện được trả về trong corpus AI |
| Hồ sơ có bình luận công khai trong 90 ngày | 16/366 | Có 511 bình luận trong corpus hiện truy xuất được |
| Hồ sơ có phí đã xác nhận | 0/366 | Không có căn cứ công khai đủ tin cậy để điền phí |

### Bộ lọc trong ảnh: Gia dụng · TikTok · từ 500.000 follower

Supabase có 3 hồ sơ phù hợp bộ lọc này. Số bài hợp lệ 90 ngày lần lượt là 2, 0 và 1 cho cả ER lẫn AF; không hồ sơ nào đạt ngưỡng 10 bài. Vì vậy trạng thái “0 hồ sơ đủ dữ liệu AF” phản ánh ngưỡng mẫu, không có nghĩa là không có KOC nào hoặc mọi bài đều thiếu số tương tác.

## Bổ sung dữ liệu công khai

Thư mục `data/raw/tiktok-public-videos` có 630 bản chụp trang TikTok công khai. Sau khi lọc theo thời gian và đủ lượt xem, thích, bình luận, chia sẻ, lưu, có 589 dòng hợp lệ trong cửa sổ một năm tính từ lúc thu thập. Các dòng nhập mới đều đối chiếu ID người tạo nội dung với hồ sơ đã có; không tạo KOC mới từ tên hiển thị.

Trong phần bổ sung từ bản chụp đã có, 8 quan sát được ghi vào Supabase; 11 ứng viên xung đột với dữ liệu tại cùng thời điểm nên bị từ chối, không ghi đè số cũ hoặc sửa thời gian. Sau đó mình lấy lại 484 URL bài gần đây đang thiếu trong payload metric: 415 quan sát được nhập, còn 69 URL trả HTTP 422 vì không có metadata công khai đủ hợp lệ. Lượt rà đúng cửa sổ 20 bài mà công thức dùng phát hiện thêm 7 URL; cả 7 đã lấy và nhập thành công. Tổng cộng có 431 quan sát mới được ghi trong lượt này; không tạo hồ sơ KOC mới.

Các quan sát mới được gắn nguồn TikTok và `exclude_from_ai_training=true`. Kiểm tra lại sau nhập cho thấy ER và AF tổng hợp chưa đổi: những bài mới nằm ngoài 20 quan sát mà công thức hiện dùng, nên không làm thay đổi số đang hiển thị. Dữ liệu bài vẫn được lưu để truy vết và dùng khi cửa sổ mẫu được tính lại.

## Trạng thái AI liên quan đến số liệu

- Phân loại nội dung `20261220T135717Z-2a8360ff` và cảm xúc `20261215T155425Z-3c68abcb` đang hoạt động ở mức **pilot**; model ER forecast chưa hoạt động và chưa được nghiệm thu. Vì vậy PF/Fit không thể được trình bày như dự báo đã kiểm chứng.
- PP và CES cần dữ liệu bình luận, nội dung cùng đầu ra mô hình. Hiện chỉ 16 hồ sơ có bình luận trong cửa sổ 90 ngày, nên không có căn cứ để điền các điểm này cho cả 366 KOC.
- Số liệu phí, doanh thu, đơn hàng và ROAS cần báo giá hoặc kết quả chiến dịch đã xác nhận; không suy ra chúng từ follower hay ER.

## Quyết định về nguồn bổ sung

KOL.gov.vn công khai bộ dữ liệu tiếng Việt; trang ghi ngày xuất bản 01/07/2025 và các trường follower, lượt xem, lượt thích. CSV tải được để audit schema có 2.333 dòng: 1.986 dòng có URL kênh, 1.431 có follower dương, 904 có view dương, 358 có like dương và 552 ghi `identity_verified=true`. Số dòng khác số trên trang; nhiều giá trị trống/0. Từng dòng không có ngày đo, comment, share, save hoặc caption. Vì vậy không nhập Supabase, không gán follower/view/like là hiện tại và không gộp vào ER 90 ngày. Bản audit tạm nằm trong `.local`, không thuộc repo. Tham khảo: [Bộ dữ liệu công khai KOL.gov.vn](https://kol.gov.vn/data/kol).

## Tài liệu triển khai trong dự án

- `database/supabase/022_public_tiktok_sources.sql` — lưu nguồn TikTok công khai qua luồng duyệt nhập.
- `database/supabase/030_koc_metrics_history_fallback.sql` — dùng lịch sử có nguồn khi thiếu 10 bài hợp lệ trong 90 ngày.
- `apps/backend/app/modules/metrics.py` — công thức ER, AF và điều kiện đầu vào.
- `database/supabase/021_ai_runtime.sql` — corpus bài và bình luận dùng cho AI.
