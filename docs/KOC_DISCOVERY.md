# Tìm Ứng Viên Trước Khi Quét

Luồng mới: **từ khóa → danh sách ứng viên riêng → chọn/bỏ qua → xác nhận chi phí quét chi tiết → xem số liệu → xác nhận lưu KOC**. Không cần biết sẵn username từng người, không tự đưa mọi kết quả tìm kiếm vào kho KOC chính.

## Cài Đặt

1. Sau `016`, chạy [017_koc_discovery.sql](../database/supabase/017_koc_discovery.sql) trong Supabase SQL Editor. Không chạy lại schema/seed hoặc migration cũ sau file mới. File chạy lại được, không gọi Apify hay tạo hồ sơ KOC mẫu.
2. Dùng cấu hình Apify đã có trong **`E:\pbl6\.env` ở thư mục gốc**. `apps/backend/.env` không được `Settings.load()` đọc. Giữ nguyên thông tin Supabase và token đang dùng; không gửi token lên chat/Git.

```dotenv
APIFY_ENABLED=true
APIFY_TOKEN=THAY_BANG_TOKEN_CUA_BAN
APIFY_MAX_CHARGE_USD=1.00
```

3. Khởi động lại backend rồi tải lại web:

```powershell
cd E:\pbl6
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Chỉ **Admin hệ thống đang hoạt động** được tìm ứng viên, đọc lịch sử nguồn và tạo lượt quét. Giữ nguyên luồng duyệt nghiệp vụ của cả bốn vai trò.

## Sử Dụng

1. Đăng nhập tại `http://127.0.0.1:8000/app`, mở **Kho dữ liệu KOC → Tìm ứng viên → Tìm theo từ khóa**.
2. Điền 1–5 từ khóa không trùng, mỗi dòng một từ khóa, ví dụ `review mỹ phẩm` và `skincare Việt Nam`. Điền ngành hàng do người dùng kiểm tra, không phải nhãn ngành do AI xác nhận.
3. Chọn tối đa video mỗi từ khóa: 1–20, mặc định 10. Xác nhận giới hạn chi phí cho lượt tìm rồi bấm **Tìm ứng viên**. Đây là một run Apify, có thể tính phí.
4. Khi hoàn tất, xem tên, username/link hồ sơ, bio, followers nếu có và video nguồn đã giúp tìm ra tài khoản. Tìm/lọc theo trạng thái; đánh dấu chọn, bỏ qua hoặc khôi phục. Lựa chọn được lưu, có thể đóng rồi mở lại danh sách.
5. Chọn tối đa **2 ứng viên mỗi đợt**, bấm **Quét đã chọn**. Điền giới hạn bài mỗi tài khoản và **tổng giới hạn chi phí quét chi tiết**, xác nhận riêng rồi bấm **Bắt đầu quét**. Lượt tìm và lượt quét chi tiết là hai bước có thể tính phí khác nhau.
6. Mở tiến độ từng tài khoản. Khi có dữ liệu, đi tiếp **Xem lô dữ liệu → kiểm tra nguồn/quyền hiển thị → Duyệt và nhập** như [luồng quét từ username](KOC_SCANS.md). Chỉ bước xác nhận nhập mới tạo/cập nhật hồ sơ trong kho chung của Marketing.

## Cách Tìm Và Giới Hạn

Web tìm **video theo từ khóa rồi lấy tác giả làm ứng viên**, dùng `searchQueries`, `searchSection="/video"`, `resultsPerPage`, `scrapeAdditionalAuthorMeta=true` của [Clockworks TikTok Scraper](https://apify.com/clockworks/tiktok-scraper/input-schema). Cách này có video nguồn để kiểm tra nội dung thực tế. Khác với cấu hình `/user` khi tìm trực tiếp hồ sơ trong Apify Console: web chưa cung cấp chế độ đó.

- Tối đa 5 × 20 = 100 dòng video; số tài khoản độc nhất thường ít hơn. Không bảo đảm trả đủ số yêu cầu hoặc toàn bộ KOC của một ngành/quốc gia; kết quả có thể gồm shop, thương hiệu hay tài khoản không phù hợp.
- Gộp theo ID TikTok ổn định trong cùng lượt tìm, lưu tối đa 5 bằng chứng nguồn mỗi ứng viên. Username trùng nhiều ID, hồ sơ mâu thuẫn, dữ liệu riêng tư hoặc dòng thiếu nguồn hợp lệ bị loại và ghi cảnh báo.
- Thiếu followers để `NULL`, số rút gọn không đoán thành số chính xác. Không tự tạo audience, giá, ER, điểm Fit hoặc nhãn cảm xúc từ kết quả tìm kiếm.
- Ngày quan sát trong báo cáo là mốc hoàn tất run từ provider, không phải thời gian đo chính xác từng dòng. Followers là snapshot của lượt tìm, không phải realtime hay followers tại ngày đăng.
- Ứng viên và lệnh chọn nằm trong bảng riêng, chỉ Admin tạo danh sách được đọc. Chưa train AI; các hàng có `exclude_from_ai_training=true`. Quét chi tiết xong vẫn cần kiểm tra/xác nhận lô trước khi công bố KOC.
- Khi chuyển sang quét chi tiết, giữ cả username và ID từ ứng viên. Nếu username đã đổi chủ hoặc kết quả không khớp ID, chặn nhập thay vì tự gộp nhầm.

## Chi Phí Và Khôi Phục

- Tổng chi phí quét chi tiết được chia đều, làm tròn xuống cent cho tối đa 2 tài khoản. Ví dụ tổng 0,51 USD cho 2 người: mỗi run tối đa 0,25 USD, tổng được phân bổ 0,50 USD. Đây là giới hạn, không phải dự toán hoặc số tiền chắc chắn sẽ bị tính.
- Cả lượt tìm và lượt quét con dùng giới hạn của `016`: tối đa 10 job mỗi Admin trong 24 giờ, tối đa 2 job đang hoạt động được tạo trong một giờ gần nhất. Vì vậy có thể phải chờ job cũ hoàn tất rồi mới quét tiếp.
- Tạo các job con trong một giao dịch. Nếu người thứ hai không thể tạo do giới hạn/trùng tài khoản, không tạo dở một phần và chưa gọi provider cho người thứ nhất.
- Thử lại cùng mã lệnh không tạo thêm job. Mỗi run chỉ được dispatch một lần, không tự retry POST có thể tính phí khi chưa rõ kết quả. Nếu mất phản hồi khi gửi form, các trường được khóa để thử lại đúng yêu cầu cũ; kiểm tra lịch sử trước khi tạo lượt mới.
- Đóng tab không dừng run trên Apify. Job được lưu bền, có thể mở lại; giao diện cập nhật mỗi 5 giây khi mở và đang được nhìn thấy. Run có timeout 300 giây; chưa có cron tự đồng bộ hoặc tự nhập nền.
- **Dừng tìm** gửi abort tới cùng run; không hoàn tác chi phí đã phát sinh. Run failed/aborted/timed-out không được dùng để tạo danh sách một phần.

Tài liệu API/secret ở [hướng dẫn quét](KOC_SCANS.md). Dữ liệu công khai và chi phí scraper không tự chứng minh quyền dùng để hiển thị hay train; Admin cần kiểm tra nguồn và quyền sử dụng.

## Kiểm Thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_koc_discovery.py apps/backend/tests/test_koc_scans.py apps/backend/tests/test_koc_imports.py -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_discovery_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_import_qa
```

HTTP provider được mock; PostgreSQL chạy trong RAM. Kiểm tra phân quyền/CSRF, chống trùng, lựa chọn bền, nguồn, giới hạn/tổng chi phí, rollback, retry không tạo thêm run, ID đổi chủ, xác nhận nhập và hồ sơ Marketing ở 1440/390/320 px. Chưa gọi Apify trả phí hoặc chạy migration lên Supabase thật.
