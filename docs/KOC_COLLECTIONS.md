# Thu Thập Sâu KOC

Tách khỏi quét nhanh `016` và tìm ứng viên `017`. Luồng mới: **chọn/nhập KOC → xác nhận tổng trần chi phí → xếp hàng → worker lấy lịch sử và mẫu bình luận → xem dữ liệu thiếu → Admin duyệt nhập**.

## Cài Đặt

1. Database đã có `017`: chạy riêng [018_koc_collections.sql](../database/supabase/018_koc_collections.sql) trong Supabase SQL Editor. Không chạy lại schema/seed. Migration không gọi Apify hoặc train AI.
2. Backend và worker đều đọc `.env` tại thư mục gốc. Giữ cấu hình Supabase hiện có; bật `APIFY_ENABLED=true`, có `APIFY_TOKEN`, và `APIFY_MAX_CHARGE_USD` từ `1.00` đến `5.00` cho tính năng mới. Đây là giới hạn tổng của một tác vụ, không phải phí thực tế cố định.
3. Token cần quyền cho cả `clockworks/tiktok-scraper` và `clockworks/tiktok-comments-scraper`, đọc run/dataset và abort. Kiểm tra Pricing/giới hạn Apify trước khi xác nhận; không bỏ trần USD để thử lại.
4. Backend chạy như cũ:

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

5. Worker **tự khởi động cùng backend** khi Supabase và Apify đã cấu hình. Không cần terminal thứ hai. Khi cập nhật từ bản cũ, khởi động lại backend một lần để bật worker; chỉ tải lại trang web không khởi động worker của backend cũ.

Worker đọc tiếp hàng đợi và run ID đã lưu, kể cả tác vụ tạo từ trước. Không tạo tác vụ mới để thay thế tác vụ đang chờ. Giữ nguyên trần chi phí và cơ chế không gửi lại POST khởi chạy khi kết quả chưa rõ.

Nếu triển khai worker ở process/server riêng, đặt `APIFY_COLLECTION_WORKER_ENABLED=false` cho backend rồi chạy:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.app.workers.koc_collections
```

Worker riêng chạy foreground, dừng bằng Ctrl+C. `--once` xử lý tối đa một bước, không phải toàn bộ tác vụ. Cả hai chế độ dùng cùng lease trong database để tránh khởi chạy trùng. Tắt backend sẽ dừng worker tích hợp; tác vụ đang chạy trên Apify vẫn tiếp tục cho tới trạng thái kết thúc/timeout.

## Khi Tác Vụ Chờ Lâu

- Toàn trang kho tự cập nhật khoảng mỗi 5 giây khi đang được xem, kể cả khi chưa có tác vụ. Hồ sơ/lô nhập tự đổi ngay sau duyệt nguồn; thay đổi từ tab khác được đồng bộ ở chu kỳ kế tiếp. Không cần mở hộp thoại hoặc tải lại trang. Xem [cách tự cập nhật kho](KOC_DATA_IMPORT.md#tự-cập-nhật-kho-dữ-liệu).
- Hộp thoại hiện số phút đã chờ, lần cập nhật gần nhất và trạng thái worker. Hơn 2 phút không có bước mới sẽ hiện cảnh báo; worker không phản hồi quá 90 giây cũng có cảnh báo riêng.
- Nếu báo chưa có worker, khởi động lại backend với cấu hình trên. Nếu worker báo thiếu RPC/bảng hoặc quyền, kiểm tra migration `018`, secret key backend và quyền `service_role`.
- Mỗi Actor được gửi `timeout=300` giây. Đây là giới hạn của một lượt trên Apify, không phải cam kết tổng thời gian hoàn tất cả hàng đợi. Chờ nhiều giờ cần kiểm tra worker/cập nhật tiến độ, thay vì tăng số bài hoặc tạo lại lượt có thể tính phí.
- Tác vụ có run ID tiếp tục đọc cùng run; trạng thái **Cần kiểm tra Apify** cần đối chiếu Console, không tự trả phí cho lượt thay thế.

## Sử Dụng

Admin hệ thống → **Kho dữ liệu KOC → Thu thập sâu**. Có thể mở form từ biểu tượng lớp trong danh sách ứng viên, điền sẵn username/ngành/ID nền tảng để tránh đổi nhầm người. Chọn ứng viên chưa tự mua lượt quét.

- Lịch sử: tối đa 20–500 bài trong **365 ngày**, mặc định **50** để thử dữ liệu ban đầu, bộ lọc `365 days`, thứ tự mới nhất. Có thể tăng giới hạn khi cần; không bảo đảm đã lấy toàn bộ 12 tháng.
- Bình luận: chọn 1–10 bài mới nhất trong 90 ngày đã lấy được; 1–50 bình luận/bài, mặc định **3 × 10 = 30**. Không lấy replies. Provider có thể trả ít hơn hoặc không có bình luận.
- Hai trần riêng, mỗi trần từ 0,50 USD; tổng không vượt backend, tối đa 5 USD. Mặc định 0,50 + 0,50 USD. Không dùng toàn bộ trần tổng cho mỗi lượt. Lượt bình luận chỉ chạy sau lịch sử hợp lệ và có bài phù hợp.
- **Tạo tác vụ** xác nhận chi phí cho hai lượt. Đóng web không hủy job; worker tiếp tục khi backend/process worker riêng còn chạy. Dừng process chứa worker sẽ ngừng xử lý bước tiếp theo nhưng không tự dừng Actor đã được Apify chấp nhận.
- **Dừng / hủy** gửi yêu cầu dừng. Worker abort đúng run nếu còn chạy, chờ trạng thái kết thúc rồi hủy. Chi phí đã phát sinh không được hoàn tác. Hủy trong lúc POST đang gửi vẫn có thể phát sinh một lượt.

## Nguồn Và Chỉ Số

Worker chỉ tạo nguồn chờ duyệt. Xem trước hiển thị số bài lịch sử, bài trong 90 ngày, bình luận, bài có bình luận và trạng thái từng chỉ số.

| Thành phần | Cách xử lý |
| --- | --- |
| ER trung vị, AF thô | Bộ số học hiện có, tối đa 20 bài mới nhất trong 90 ngày; thiếu đầu vào vẫn thiếu |
| AF chuẩn hóa | Sau duyệt nhập, panel Marketing tính theo cohort hiện có; một hồ sơ không đủ nhóm đối chiếu |
| PP | Chờ brief, mô hình tương đồng/phân loại/cảm xúc và kiểm tra độ bao phủ lịch sử |
| CES | Chờ mô hình cảm xúc/trùng lặp và nhóm đối chiếu; mẫu bình luận không đại diện chắc chắn cho toàn bộ khán giả |
| PF, Fit | Chờ mô hình và đủ thành phần/ngữ cảnh chiến dịch |

Không suy diễn audience, phí booking, doanh thu, đơn hàng hoặc followers lịch sử. Không điền 0 vào trường thiếu. Tính được từ mẫu ít bài không đồng nghĩa đủ dữ liệu đáng tin cậy hoặc đủ dữ liệu train.

Nếu lượt bình luận thất bại rõ ràng, giữ lịch sử đã quan sát và ghi lý do thiếu; không tự chạy lại. Mất phản hồi khởi chạy chuyển **Cần kiểm tra Apify**, không giả định chưa tính phí. Nếu không có bài hợp lệ trong 90 ngày, vẫn xem báo cáo riêng nhưng chưa thể duyệt nhập theo hợp đồng nguồn `015`; không mở rộng cửa sổ ER để làm đủ số.

Khi Admin xác nhận nguồn/quyền hiển thị rồi **Duyệt và nhập**, một transaction dùng lại kiểm tra nguồn `015`, ghi hồ sơ/bài 90 ngày và lưu riêng:

- `koc_content_history`: bản quan sát nội dung 365 ngày, không trộn bài cũ vào ER/AF.
- `koc_comment_observations`: mẫu bình luận gắn đúng bài, ID ổn định, thời điểm và nguồn. Không lưu username, ID tác giả bình luận, email, avatar hoặc cookie từ metadata nguồn.
- `koc_collections`: job, lease, tiến độ và nguồn chờ riêng của Admin tạo tác vụ.

Tất cả nguồn mới giữ `exclude_from_ai_training=true`. Thu thập được không chứng minh quyền huấn luyện; dataset AI phải kiểm tra quyền sử dụng và chất lượng riêng. Không thay đổi luồng duyệt chiến dịch.

## An Toàn Và Tiếp Tục

Không lưu JWT người dùng vào database. API kiểm tra Admin/chủ job; hai RPC worker chỉ cấp EXECUTE cho `service_role`. Không cấp quyền bảng trực tiếp cho các role API. Secret key chỉ dùng phía backend.

Mỗi bước có khóa hàng và lease để nhiều worker không cùng khởi chạy một bước. Lease khởi chạy hết hạn chuyển **Cần kiểm tra Apify**, không gửi POST lại. Đọc run/dataset có thể tiếp tục sau restart; nhiều lỗi đọc liên tiếp thì dừng để đối chiếu, không tạo run mới.

Mỗi Admin tối đa 5 tác vụ/24 giờ và 2 tác vụ đang chờ/chạy; không thu thập sâu trùng username đang xử lý. UUID yêu cầu chống tạo/duyệt nhập lặp khi mất phản hồi. Admin bị khóa không được khởi chạy bước mới. Không dùng cookie/proxy để vượt tài khoản riêng tư.

## Kiểm Thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_koc_collections.py apps/backend/tests/test_koc_imports.py -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.koc_collection_qa
```

Test dùng HTTP giả lập và PostgreSQL RAM, không chạy Actor hoặc ghi Supabase thật. Hai bộ đầu vào đã được đối chiếu bằng API `validate-input`, không khởi chạy Actor. Cần nghiệm thu có kiểm soát sau khi team chạy migration và cấu hình worker.

Nguồn chính thức: [TikTok Scraper](https://apify.com/clockworks/tiktok-scraper/input-schema), [TikTok Comments Scraper](https://apify.com/clockworks/tiktok-comments-scraper), [kiểm tra input](https://docs.apify.com/api/v2/actor-validate-input-post).
