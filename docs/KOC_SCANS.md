# Quét KOC Từ TikTok

Luồng: **nhập @username/link hồ sơ → quét Apify → kiểm tra nguồn → xem chỉ số → xác nhận lưu → Marketing dùng hồ sơ**. Không phải tải JSON thủ công. Màn này nằm trong **Admin hệ thống → Kho dữ liệu KOC → Quét TikTok**. Không đổi bốn vai trò hoặc luồng duyệt chiến dịch.

Chưa có danh sách username: dùng [Tìm ứng viên theo từ khóa](KOC_DISCOVERY.md), cần migration `017` sau `016`. Danh sách được giữ riêng trước khi chọn người để quét chi tiết.

Cần thêm lịch sử nội dung 365 ngày và mẫu bình luận: dùng [Thu thập sâu KOC](KOC_COLLECTIONS.md), migration `018` và worker Python riêng. Quét nhanh bên dưới vẫn chỉ lấy nguồn bài 90 ngày, không tự chạy thêm lượt bình luận.

## Bật Chức Năng

1. Database đã chạy đến `015`: chạy [016_koc_scans.sql](../database/supabase/016_koc_scans.sql) trong Supabase SQL Editor. Không chạy lại schema/seed. File mới chỉ tạo bảng/RPC lưu tiến độ, không khởi chạy Apify hoặc tạo KOC.
2. Vào Apify Console → **Settings → API & Integrations**, tạo token riêng cho ứng dụng. Xem [hướng dẫn token chính thức](https://docs.apify.com/integrations/api). Token cần quyền chạy Actor Clockworks, đọc run/dataset và dừng run; ưu tiên giới hạn quyền phù hợp.
3. Thêm cấu hình dưới đây vào `E:\pbl6\.env` ở thư mục gốc, không phải `apps/backend/.env`; không commit token hoặc gửi lên chat:

```dotenv
APIFY_ENABLED=true
APIFY_TOKEN=THAY_BANG_TOKEN_CUA_BAN
APIFY_MAX_CHARGE_USD=1.00
```

4. Khởi động lại backend rồi tải lại web. Chỉ Admin đang hoạt động được dùng API quét. Token không trả về trình duyệt, không ghi trong URL hoặc lô dữ liệu.

Link/ID run chỉ giữ trong job/lô của Admin; hồ sơ KOC chung chỉ giữ link nguồn TikTok. Migration cũng thay link run cũ ở metadata của hồ sơ nhập bằng link hồ sơ công khai, không thay các trường khác. Đây là để không lộ đường truy cập storage của provider cho các doanh nghiệp dùng kho KOC.

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mặc định quét bị tắt và token trống. Luồng [nhập tệp JSON](KOC_DATA_IMPORT.md) vẫn dùng được mà không cần token.

## Sử Dụng

1. Mở `http://127.0.0.1:8000/app`, đăng nhập Admin → **Kho dữ liệu KOC → Quét TikTok**.
2. Nhập `@username`, username hoặc link đầy đủ `https://www.tiktok.com/@username`. Không nhập tên hiển thị như “Linh review”, vì có thể trùng người; không nhận link rút gọn hoặc link bài đăng.
3. Điền ngành hàng đã kiểm tra. Chọn tối đa bài trong 90 ngày, từ 20 đến 500, mặc định 200. Đây là giới hạn, không bảo đảm thu đủ số bài hoặc toàn bộ lịch sử.
4. Chọn giới hạn chi phí USD, không vượt `APIFY_MAX_CHARGE_USD`; xác nhận chi phí và quyền thu thập dữ liệu công khai. Chỉ lúc bấm **Bắt đầu quét** mới tạo run có thể tính phí.
5. Theo dõi tiến độ. Có thể chọn **Dừng quét**; chi phí đã phát sinh không được hoàn tác. Đóng tab không dừng run trên Apify; run có timeout 300 giây. Mở lại lịch sử để tiếp tục kiểm tra kết quả.
6. Khi hoàn tất, xem bảng chỉ số và đầu vào thiếu. Chọn **Xem lô dữ liệu**, kiểm tra hồ sơ/bài đăng, xác nhận nguồn/quyền hiển thị rồi **Duyệt và nhập**. Quét xong chưa tự công bố hồ sơ hoặc đưa vào training.

Giao diện kiểm tra run mỗi 5 giây khi đang mở và tab được nhìn thấy. Job lưu trong Supabase nên không mất tiến độ khi reload/backend khởi động lại. Sau khi đóng tab, việc tải kết quả vào lô chờ tiếp tục khi mở job và cập nhật; chưa có worker nền/cron tự nhập.

## Dữ Liệu Và Chỉ Số

Collector cố định [Clockworks TikTok Scraper](https://apify.com/clockworks/tiktok-scraper), một tài khoản mỗi job. Dùng `profiles`, `profileScrapeSections=["videos"]`, `profileSorting="latest"`, `oldestPostDateUnified="90 days"`; tắt tải media, không quét danh sách follower/following. Bộ lọc ngày có thể tính phí; xem [schema chính thức](https://apify.com/clockworks/tiktok-scraper/input-schema).

| Thành phần | Kết quả hiện tại |
| --- | --- |
| Hồ sơ, followers, bio | Đọc từ nguồn; thiếu vẫn `NULL`, không đoán audience hoặc phí |
| Bài đăng | Caption, link, ngày đăng, views/likes/comments/shares/saves nếu nhà cung cấp trả về |
| ER trung vị | Tối đa 20 bài mới nhất trong 90 ngày, chỉ dùng bài đủ đầu vào và views > 0 |
| AF thô | Tính khi đủ tương tác và followers hợp lệ; không giả followers tại ngày đăng |
| AF chuẩn hóa | Cần nhóm đối chiếu; hồ sơ Marketing sau khi lưu dùng các KOC cùng ngành/bậc/nền tảng đã có |
| PP | Chưa tính: cần brief, độ tương đồng, ngành nội dung 12 tháng và cảm xúc |
| CES | Chưa tính: cần nhóm đối chiếu, cảm xúc bình luận và trùng lặp nội dung |
| PF/Fit | Chưa tính: cần ngữ cảnh chiến dịch, mô hình dự đoán và đủ các thành phần |

Một lần quét không tự cung cấp bình luận đầy đủ, audience riêng tư, lịch sử followers, đơn hàng, doanh thu hoặc toàn bộ nội dung 12 tháng. Không thể bảo đảm “tên một KOC → có ngay tất cả điểm AI”. Độ bao phủ 90 ngày luôn được ghi chưa xác minh, kể cả khi số bài ít hơn giới hạn. Số bài thu được không nên coi là toàn bộ hoạt động để diễn giải Act.

Snapshot dùng `finishedAt` của run từ API làm mốc quan sát đại diện, không phải thời gian đo chính xác từng bài. Nguồn vẫn là bên thứ ba chưa xác minh. Giữ `exclude_from_ai_training=true`, không tự train/inference.

## Chi Phí Và Thử Lại

- `maxTotalChargeUsd` và timeout được gửi trong tham số API; client không chọn Actor hoặc URL tùy ý. Kiểm tra giá/số dư/phụ phí trên Apify trước khi chạy; giới hạn quá thấp có thể làm run không thu đủ dữ liệu.
- Mỗi Admin tối đa 10 job trong 24 giờ và 2 job đang hoạt động trong một giờ gần nhất. Chặn username đang được quét, kể cả Admin khác. Nút dừng gửi abort đến cùng run, không tạo run mới.
- Cùng mã yêu cầu và nội dung không tạo thêm job. PostgreSQL cho phép khởi chạy một lần; không tự retry POST trả phí khi chưa rõ đã tạo run hay chưa.
- Apify trả mã từ chối đầu vào/quyền/hạn mức đã nhận diện trước khi tạo run: job chuyển **Chưa hoàn tất**, kèm HTTP status, mã lỗi và bước bị lỗi. Mất phản hồi, HTTP 5xx hoặc lỗi chưa xác định vẫn chuyển **Cần kiểm tra trên Apify**; không kết luận rằng chưa bị tính phí.
- Trạng thái **Cần kiểm tra trên Apify**: kiểm tra run gần nhất ở Console. Chưa khôi phục tự động run thiếu ID; nếu run đã xong, xuất dataset và dùng màn nhập JSON. Không tạo job mới liên tục để thử lại.
- Lỗi đọc run/dataset có thể cập nhật lại cùng run, không khởi tạo run khác. Run failed/aborted/timed-out không nhập dữ liệu một phần.
- Chỉ kết quả đúng username mới được chuẩn hóa. Lỗi nguồn, trùng/mâu thuẫn, quá 5 MB hoặc vượt số dòng đã chọn bị chặn. Lô chờ giữ hạn 24 giờ và kiểm tra của `015`.

Công cụ không vượt tài khoản riêng tư hoặc kiểm soát truy cập TikTok. Dữ liệu công khai/thu phí không tự chứng minh quyền dùng để hiển thị hay train; Admin cần kiểm tra trước khi xác nhận.

## Lỗi Kết Nối HTTPS

Nếu đã bật Apify và có token nhưng quét báo lỗi kết nối, có thể Python không nhận chứng chỉ của mạng đang dùng (`CERTIFICATE_VERIFY_FAILED`). Kết nối Apify dùng `ssl.create_default_context()` giống Supabase, nhận kho chứng chỉ tin cậy của hệ điều hành và vẫn kiểm tra chứng chỉ/tên miền. Không sửa thành `verify=False`.

Sau khi cập nhật code, khởi động lại backend nếu không chạy `--reload`, rồi tải lại trang. Job đang **Đang quét** có thể bấm **Cập nhật** để đọc tiếp cùng run. Job **Cần kiểm tra trên Apify** không tự khởi chạy lại: đối chiếu Console trước; nếu run đã chạy thành công, dùng dataset của run đó để nhập JSON thay vì mua lượt quét khác. Không cần chạy lại migration hoặc seed cho bản sửa TLS này.

Tham khảo: [cấu hình TLS của HTTPX](https://www.python-httpx.org/advanced/ssl/), [kho chứng chỉ mặc định của Python](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.load_default_certs).

## Apify Từ Chối Yêu Cầu

Thông báo mới phân biệt bước tạo lượt quét, đọc tiến độ, đọc kết quả và dừng quét. Chỉ hiển thị mã lỗi đã nhận diện và tên trường cấu hình, không trả nguyên phản hồi nhà cung cấp hoặc token lên web.

- `HTTP 400, invalid-input`, trường `oldestPostDateUnified`: bản cũ gửi chuỗi `"90"`. Schema kiểm tra thực tế yêu cầu ngày ISO hoặc khoảng thời gian có đơn vị; bản sửa gửi `"90 days"`. Quét từ khóa không dùng trường này nên có thể vẫn chạy khi quét hồ sơ lỗi. Khởi động lại backend để nhận bản sửa, không cần chạy SQL.
- `max-total-charge-usd-below-minimum`: mức trần USD đã chọn thấp hơn mức tối thiểu của Actor. Kiểm tra Pricing trên Apify, kể cả giới hạn mỗi tài khoản khi chia tổng chi phí cho nhiều ứng viên. Không tự tăng tiền hoặc bỏ giới hạn để thử lại.
- `invalid-token`, `insufficient-permissions`, HTTP 401/403: kiểm tra token backend và quyền cho đúng thao tác. Đọc Actor hoặc tìm từ khóa được không tự chứng minh quyền đọc mọi run/dataset.
- `concurrent-runs-limit-exceeded`, HTTP 429: chờ lượt hiện tại hoặc giới hạn tần suất, không bấm tạo nhiều lượt để thử.

Đã đối chiếu riêng cấu hình hồ sơ bằng [API validate-input](https://docs.apify.com/api/v2/actor-validate-input-post): đầu vào cũ trả HTTP 400; đổi bộ lọc thành `"90 days"` trả HTTP 200 với `valid=true`. Kiểm tra schema không khởi chạy Actor. Lượt đã lưu thông báo cũ không tự đổi nội dung: đối chiếu Console trước khi tạo lại để tránh mua lượt quét lặp.

## Kiểm Thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_koc_scans.py apps/backend/tests/test_koc_imports.py -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_import_qa
```

Dùng HTTP mock và PostgreSQL RAM: chưa gọi Apify thật, chưa phát sinh chi phí, chưa chạy migration trên Supabase thật. Có kiểm tra quyền/CSRF/token, giới hạn, lease/chống khởi chạy lặp, tiến độ, ER/AF, thiếu đầu vào AI và lưu hồ sơ sang Marketing trên desktop/mobile. Cần nghiệm thu một run thật sau khi team tự cấu hình token và chạy migration.

API: [khởi chạy](https://docs.apify.com/api/v2/actors-runs-post), [đọc run](https://docs.apify.com/api/v2/actor-run-get), [đọc dataset](https://docs.apify.com/api/v2/dataset-items-get).
