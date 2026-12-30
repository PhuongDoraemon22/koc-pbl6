# Nhập Hồ Sơ KOC

Luồng đã có: **JSON Apify → kiểm tra → xem trước → Admin xác nhận → Supabase → Marketing xem hồ sơ**. Đây là bộ nhập dữ liệu, không phải crawler tự chạy. Không đổi quyền hoặc luồng duyệt chiến dịch.

**Muốn nhập @username và quét ngay trên web:** dùng [Quét TikTok](KOC_SCANS.md), migration `016` sau `015` và token Apify ở backend. Không cần xuất/tải JSON thủ công cho luồng đó. Tài liệu dưới đây dành cho nhập tệp hoặc khôi phục dataset đã có.

## 1. Bật Trên Dự Án

Nếu database đã chạy đến `014`, chạy [015_koc_data_import.sql](../database/supabase/015_koc_data_import.sql) trong Supabase SQL Editor. Không chạy lại schema/seed hoặc migration cũ sau file mới. File chạy lại được; không tạo KOC mẫu, user hoặc dữ liệu AI.

Khởi động backend như cũ:

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở `http://127.0.0.1:8000/app`, đăng nhập **Admin hệ thống → Kho dữ liệu KOC**. Không cần thêm Apify API key vào `.env` vì web chỉ đọc tệp tải lên. Secret Supabase vẫn chỉ ở backend; RPC nhập chạy bằng JWT người đang đăng nhập, kiểm tra lại quyền trong database.

Danh sách hồ sơ mặc định **10 hồ sơ/trang**, có lựa chọn 10/20, nút **Trước/Sau**, khoảng hồ sơ đang xem và **Trang x/y**. Tìm kiếm hoặc đổi số hồ sơ/trang trở về trang 1; tự đồng bộ giữ trang đang xem khi còn hợp lệ. Nếu tổng hồ sơ không vượt kích thước trang thì nút chuyển trang bị vô hiệu. Backend dùng lại RPC khối 20 hồ sơ hiện có, không cần migration mới.

## 2. Có Tệp JSON Từ Đâu?

Dùng [TikTok Scraper của Clockworks trên Apify](https://apify.com/clockworks/tiktok-scraper), xuất kết quả bài đăng kèm `authorMeta`. Xem [schema đầu vào chính thức](https://apify.com/clockworks/tiktok-scraper/input-schema) trước khi chạy vì nhà cung cấp có thể cập nhật định dạng và giá.

1. Tự chọn danh sách tài khoản TikTok công khai phù hợp đề tài/ngành. Không cần xin media kit để thu được các trường công khai này, nhưng vẫn phải kiểm tra điều khoản nền tảng và quyền sử dụng cho mục đích của team.
2. Trong Actor, chọn thu thập video từ hồ sơ, sắp xếp mới nhất; thử với 2–3 tài khoản trước. Có thể bắt đầu với cấu hình dưới đây sau khi thay username.
3. Tắt tải video/ảnh/phụ đề nếu không cần. Kiểm tra dự toán và đặt giới hạn chi phí phù hợp trước khi tự chạy trên Apify; ứng dụng này không chạy Actor hay thanh toán thay bạn.
4. Sau khi run xong, mở dataset, xuất **JSON dạng mảng** với đầy đủ trường, không chỉ xuất tên hoặc thống kê hồ sơ. Giữ bản JSON gốc tại máy; ghi lại thời điểm run thực sự thu thập dữ liệu và link run/dataset không chứa token.

```json
{
  "profiles": ["THAY_BANG_USERNAME_CONG_KHAI"],
  "resultsPerPage": 20,
  "profileScrapeSections": ["videos"],
  "profileSorting": "latest"
}
```

`20` là số bài yêu cầu cho lần thử, không bảo đảm Actor trả đủ 20 bài hoặc bao phủ toàn bộ 90 ngày. File lớn cần chia thành các lô theo cùng thời điểm thu thập, không sửa số liệu để vừa bộ nhập.

Nếu run kéo dài, thời điểm khai báo là mốc đại diện do Admin kiểm tra, không phải thời gian đo chính xác từng bài. Chưa có ánh xạ timestamp riêng từng item của nhà cung cấp. Không dùng thời điểm upload để giả làm lần thu thập mới.

## 3. Nhập Trên Web

1. Chọn **Nhập JSON Apify**, chọn tệp `.json` UTF-8.
2. Điền ngành hàng đã kiểm tra, thời điểm thu thập thực tế và link run/dataset nếu có. Ngày giờ nhập theo múi giờ trình duyệt, gửi về backend có múi giờ.
3. Chọn **Kiểm tra và xem trước**. Tệp có lỗi trả danh sách theo dòng, không nhập một phần và không tạo hồ sơ KOC. Tệp hợp lệ tạo lô chờ, chưa công bố hồ sơ.
4. Kiểm tra ID, username, followers, bài đăng, cảnh báo và mã SHA-256 của tệp. Có thể mở rộng danh sách nếu trên 20 hồ sơ/bài.
5. Xác nhận đã kiểm tra nguồn và quyền hiển thị, chọn **Duyệt và nhập**, hoặc **Hủy lô**. Sau khi nhập, mở tài khoản Marketing → Khám phá KOC để kiểm tra hồ sơ, bio, nội dung và nguồn.

Lô chờ có hiệu lực 24 giờ; mỗi Admin tối đa 20 lô chờ còn hạn. Lịch sử hiển thị 20 lô gần nhất của chính Admin đó. Có thể đóng rồi mở lại lô chờ. Nếu mất phản hồi khi lưu, thử lại cùng thao tác sẽ không tạo bản sao. Nếu hồ sơ thay đổi sau lúc xem trước, hệ thống từ chối ghi đè: hủy lô cũ, kiểm tra lại tệp và tạo lô mới.

## 4. Hợp Đồng Dữ Liệu

Giới hạn mỗi tệp: **5 MB, 500 dòng, 100 hồ sơ**. Chỉ nhận export bài đăng của TikTok Scraper; chưa nhận CSV/XLSX, API trực tiếp hay export chỉ có profile. Chấp nhận `authorMeta` lồng nhau hoặc tên trường có dấu chấm như `authorMeta.id`.

| Trường Apify | Cách dùng |
| --- | --- |
| `authorMeta.id` | ID nền tảng ổn định, lưu dạng chuỗi; bắt buộc, không thay bằng username |
| `authorMeta.name`, `authorMeta.nickName`, `authorMeta.signature` | Username, tên hiển thị, bio; thiếu tên thì hiển thị username thật |
| `authorMeta.fans` | Followers chính xác nếu có; thiếu để `NULL` |
| `id`, `webVideoUrl` | ID bài và link TikTok HTTPS tương ứng; bắt buộc |
| `createTimeISO` hoặc `createTime` | Ngày đăng có múi giờ hoặc Unix seconds; phải không sau lúc thu thập |
| `text` | Caption nếu có; nội dung luôn được escape khi hiển thị |
| `playCount`, `diggCount`, `commentCount`, `shareCount`, `collectCount` | Views, likes, comments, shares, saves; số nguyên không âm nếu có |

- Chỉ nhập bài trong 90 ngày trước thời điểm thu thập đã khai báo. Nếu không còn bài hợp lệ, từ chối lô.
- `NULL` khác `0`; số rút gọn như `1.2K` được cảnh báo và giữ chưa có, không đoán thành 1.200.
- Dòng lỗi, tài khoản riêng tư, dữ liệu đánh dấu demo, JSON trùng khóa hoặc mâu thuẫn giữa trường lồng/dotted bị từ chối.
- Dòng bài trùng hoàn toàn được gộp. Cùng ID KOC/bài nhưng thông tin mâu thuẫn trong một lần thu thập thì phải kiểm tra hoặc tách các run; không chọn ngẫu nhiên một dòng.
- Nhận diện bằng `(platform, platform_user_id)`. Username trùng hồ sơ cũ chưa có ID được chặn để team đối chiếu; không tự gộp theo tên và không tự xóa dữ liệu cũ.
- Nhập lại snapshot giống nhau không tạo bản đo thứ hai. Cùng thời điểm nhưng số liệu khác bị từ chối toàn bộ giao dịch. Snapshot mới được lưu nối tiếp, không ghi đè lịch sử; snapshot cũ không kéo hồ sơ hiện tại lùi về quá khứ.
- Followers hiện tại không được giả thành `followers_at_post`. Không tự thêm phí, audience, ER tổng hợp, tăng trưởng, điểm Fit hoặc nhãn cảm xúc.

## 5. Lưu Trữ Và AI

### Tự cập nhật kho dữ liệu

Trang **Kho dữ liệu KOC** tự đồng bộ khoảng mỗi 5 giây khi đang được xem: hồ sơ, tổng số hồ sơ theo bộ lọc, lô nhập, tìm ứng viên, quét nhanh và thu thập sâu. Duyệt nhập ở cùng trang cập nhật ngay bảng hồ sơ/lô nhập; thay đổi từ tab hoặc phiên khác xuất hiện ở chu kỳ tiếp theo mà không cần tải lại trang.

Nội dung tìm kiếm đang gõ, bộ lọc/trang đang dùng và form trong hộp thoại được giữ nguyên. Phần không đổi không được dựng lại. Khi chuyển tab nền hoặc rời trang, ngừng đồng bộ nền; quay lại tab thì cập nhật ngay. Lỗi kết nối tạm thời giữ bảng cũ và tự thử lại, có thông báo trạng thái ở đầu trang.

Khi đóng hộp thoại quét/tìm ứng viên nhưng vẫn ở trang kho, hệ thống đọc tiếp tiến độ các run đang chạy đã có ID. Mỗi lượt kiểm tra tối đa hai run trong từng danh sách, luân phiên để không bỏ sót; không tự khởi chạy job `created`/`starting`, tạo run trả phí mới hay duyệt nhập nguồn.

### Lưu trữ nguồn

`koc_import_batches` giữ dữ liệu đã chuẩn hóa theo danh sách trường cho phép và hash tệp, **không giữ toàn bộ JSON gốc**. Cookie, email, dữ liệu không nằm trong hợp đồng và URL tải media không được lưu. Các bảng mới không cho trình duyệt ghi trực tiếp; lô và lịch sử snapshot không được đưa vào workspace doanh nghiệp khác. Hồ sơ công khai đã nhập xuất hiện trong kho KOC chung; quan hệ CRM và kết quả riêng vẫn theo tenant hiện tại.

- `koc_profiles`: hồ sơ hiện tại, nguồn và thời điểm đo; followers chưa biết không bị xếp vào nhóm micro.
- `koc_profile_observations`: snapshot hồ sơ theo lần đo.
- `koc_posts`: caption/link mới nhất để trình bày tab nội dung.
- `koc_post_observations`: snapshot chỉ số bài, nối vào [bộ tính chỉ số hiện có](KOC_METRICS.md). Chỉ công thức đủ đầu vào mới có kết quả.

Nguồn được đánh dấu **bên thứ ba, chưa xác minh**. Checkbox là xác nhận của Admin, không phải hệ thống đã xác minh pháp lý. Dữ liệu công khai và việc trả phí cho scraper không tự chứng minh quyền tái sử dụng hoặc train AI.

Hồ sơ/bài/snapshot nhập được đánh dấu `exclude_from_ai_training=true`. **Chưa chạy train, inference hoặc tự tạo dataset train.** Khi triển khai AI cần quy trình riêng kiểm tra quyền sử dụng, chất lượng, nhãn và chia tập trước khi tạo dataset được phép; không tự bỏ cờ loại trừ chỉ vì import thành công.

Mẫu 20 bài không phải lịch sử đầy đủ 90 ngày; số bài thu được không nên coi là toàn bộ hoạt động thật nếu chưa bảo đảm độ bao phủ. Chưa có lịch sử followers, 12 tháng ngành nội dung, bình luận/cảm xúc hay giá hợp tác. PP/CES/PF/Fit thiếu đầu vào vẫn chưa có điểm. Đây là bước đưa nguồn thật vào hệ thống trước khi làm tiếp phần AI.

## 6. Kiểm Thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_koc_imports.py -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_import_qa
```

Kiểm thử PostgreSQL dùng PGlite RAM, bao gồm migration chạy lại, phân quyền, xem trước không tạo KOC, retry, đồng thời, rollback toàn bộ, thiếu dữ liệu, nguồn cũ/mới, công thức và chặn truy cập bảng trực tiếp. Browser QA kiểm tra upload lỗi/đúng, xác nhận, mất phản hồi, hồ sơ Marketing, escape nội dung và màn hình 1440/390/320 px. Fixture chỉ nằm trong RAM, không nhập vào Supabase thật.
