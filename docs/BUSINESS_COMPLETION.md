# Bổ Sung Web Không AI

Đối chiếu prototype v16 trong repo, `KOC.AI Studio v17.html` và SRS KOC.AI Studio v0.1 do team cung cấp. **Quyền duyệt và luồng cũ được giữ nguyên**: cấp 1, cấp cao, ngân sách, ủy quyền và quyết định tuân thủ vẫn dùng các kiểm tra hiện hành. Không sửa HTML tham chiếu, không seed KOC hoặc bật mô hình.

## Cài Đặt

Nếu database đã chạy đến `013`, chỉ chạy [014_business_completion.sql](../database/supabase/014_business_completion.sql) trong Supabase SQL Editor. Không chạy lại schema, seed hoặc các migration cũ sau file mới. Migration chạy lại được, không tự sửa bản đo cũ hoặc nâng quyền tài khoản.

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps/backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở `http://127.0.0.1:8000/app`. Nếu cổng 8000 đã có backend đang chạy với `--reload`, chỉ tải lại tab. Chưa tự chạy migration trên Supabase thật.

## Các Phần Bổ Sung

| Phần | Nghiệp vụ đã nối FE/BE |
| --- | --- |
| Chiến lược | Năm mục tiêu SRS và thanh mức kiểm soát nội dung 0–100%; vẫn đọc các nhãn mục tiêu cũ, không sinh dự đoán |
| Kết quả | Nhập thủ công hoặc CSV/XLSX; có mẫu trống, xem trước, báo lỗi theo dòng và xác nhận nhập; không nhập một phần khi tệp có lỗi |
| Chỉ số | Likes/comments/shares/saves/orders, chi phí và phương thức quy doanh thu; ER/CTR/CVR/CPV/CPE/CPM/ROAS/ROI tính từ bản đo có nguồn |
| Báo cáo | Sáu loại CSV/XLSX: kết quả, hiệu suất KOC, hợp đồng, khoản chi, nội dung và đánh giá; Excel tuần cho người duyệt; giữ chính sách cấm xuất ở doanh nghiệp/nền tảng |
| Nội dung | Bốn cột Yêu cầu/Bản nháp/Đã duyệt/Đã đăng; chọn nhiều để ghi nhận đã gửi brief hoặc nộp kiểm tra, thực hiện trong một giao dịch |
| Lịch | Tháng, tiến/lùi tháng và lọc KOC; hạn bản nháp, hạn duyệt, ngày đăng, mốc triển khai, thời điểm ký/gửi brief/kết thúc kỳ đo đã có; kéo lịch mở form xác nhận |
| Ngân sách nhóm | Quản trị doanh nghiệp tạo hạn mức; Marketing gắn chiến dịch chuẩn bị vào nhóm; giữ chỗ khi gửi duyệt và kiểm tra hạn mức khi đổi trạng thái/tăng ngân sách |
| Thương hiệu | Danh sách đối thủ cùng màu, giọng điệu, từ khóa và công bố hợp tác; giữ dữ liệu cấu hình khác khi cập nhật |
| Rủi ro | Ghi cảnh báo thủ công kèm nguồn, mức độ và KOC thuộc chiến dịch nếu có; chỉ xử lý/ngoại lệ theo quyền, không sửa hoặc xóa bằng chứng gốc |
| Nhật ký | Tìm kiếm, khoảng ngày, phân trang phía DB và chi tiết trước/sau; Admin hệ thống chỉ đọc metadata đối với nghiệp vụ tenant |
| Sức khỏe | CPU/RAM máy chạy API, bộ nhớ tiến trình, uptime và thời điểm đo thật; chỉ Admin hệ thống truy cập |
| Nhắc việc | Worker gửi thông báo trong ứng dụng cho SLA, điều kiện, công việc, lịch nội dung, rủi ro và khoản chi; chống gửi trùng từng sự kiện/người/ngày |

Board không thêm trạng thái DB giả: “Bản nháp” nhóm `submitted`/`needs_revision`, còn chip trên từng bài giữ trạng thái cụ thể. Marketing kéo bài không thể tự duyệt; bài đã đăng không đổi lịch. Trên mobile có nút đổi lịch và form thay cho kéo thả.

## Nhập Số Liệu

Mở **Kết quả → Tổng quan** hoặc **Số liệu KOC → Nhập từ tệp → Mẫu Excel**. Dòng tiêu đề dùng tên trường trong mẫu, không thay bằng nhãn khác. Dữ liệu tối đa 200 dòng, 2 MB mỗi lần. Nguồn và `measured_from`/`measured_to` bắt buộc; kỳ đo không ở tương lai.

- Để trống chỉ số chưa biết. Giá trị `0` nghĩa là đã đo bằng 0.
- Tiền nhập theo **triệu VND**. Chỉ số CPV/CPE/CPM xuất ra VND; ER/CTR/CVR/ROI hiển thị phần trăm.
- Có đủ bốn thành phần tương tác thì tổng được tính và kiểm tra khớp. Nếu chỉ có tổng tương tác từ nguồn, ER/CPE vẫn tính được nhưng không tự chia thành likes/comments/shares/saves.
- `attribution_method`: `utm`, `coupon`, `affiliate`, `unknown` hoặc để trống. Chỉ ba loại đầu mới tham gia ROAS/ROI. Doanh thu chưa quy được vẫn được lưu nhưng không coi là doanh thu do KOC tạo ra.
- Số liệu KOC dùng `campaign_koc_id` của **hợp tác trong chiến dịch**, không phải UUID hồ sơ toàn hệ thống. Sheet tra mã chỉ xuất khi chính sách cho phép.
- Không nhận công thức, macro hoặc liên kết ngoài trong Excel. Báo cáo xuất vô hiệu hóa chuỗi có thể thành công thức bảng tính.
- Một tệp chỉ có một dòng cho mỗi KOC/kỳ đo. Nhập lại ở lần khác tạo bản đo mới, không xóa lịch sử; retry cùng request không tạo trùng.
- Báo cáo tổng quan dùng bản mới nhất theo ngày kết thúc kỳ đo. Không cộng các snapshot chồng lấp. Kết quả thực tế riêng của tenant không đi vào `koc_post_observations` hoặc pipeline train.

## Hạn Mức Nhóm

Marketing chọn nhóm trong **Chiến dịch → Ngân sách** khi đang chuẩn bị kế hoạch. Hạn mức không thay ngân sách chiến dịch và không bỏ qua duyệt cấp cao.

Các trạng thái giữ chỗ: `waiting_approval`, `waiting_high_approval`, `approved`, `running`, `completed`, `analyzed`. Bản nháp chưa giữ chỗ; chiến dịch đóng/từ chối không giữ chỗ. Không gỡ nhóm ở trạng thái đang giữ chỗ. Quản trị doanh nghiệp không hạ hạn mức dưới tổng đã giữ chỗ. Chiến dịch chưa gắn nhóm tiếp tục dùng quy tắc ngân sách cũ.

## Worker Nhắc Việc

Worker dùng key backend, không có endpoint công khai hoặc key trong web. Mặc định chỉ xem trước, không tạo thông báo:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.send_reminders
.\.venv\Scripts\python.exe -m apps.backend.scripts.send_reminders --send --limit 500
```

Đây là lệnh gửi thật khi có `--send`, chỉ chạy sau khi team muốn tạo thông báo trong database. Chưa chạy lệnh này lên Supabase thật. Có thể cấu hình Windows Task Scheduler hoặc cron của máy triển khai chạy định kỳ từ thư mục gốc dự án. Chưa tự cài lịch chạy trên máy của bạn.

Mỗi batch tối đa 500 người nhận; gọi lại để xử lý phần còn lại. SQL kiểm tra tài khoản/doanh nghiệp đang hoạt động, trạng thái công việc và receipt theo ngày Việt Nam, không gửi lặp trong ngày. SLA quá hạn và công việc đến hạn trong ngày hoặc ngày mai được đưa vào hộp thư; không giả đã gửi email/SMS.

## Nghiệm Thu

| Vai trò | Việc cần thử với Supabase kiểm thử |
| --- | --- |
| Marketing | Tạo/sửa chiến lược, chọn nhóm ngân sách, gán KOC thật, brief/nộp nhiều bài, đổi lịch, nhập tệp lỗi/tệp đúng, đối chiếu số liệu và tải sáu báo cáo |
| Quản lý Marketing | Duyệt cấp 1 như trước, kiểm tra nội dung, tạo/giao/xác nhận xử lý rủi ro, Excel tuần, tìm và đọc nhật ký tenant |
| Quản trị doanh nghiệp | Thêm đối thủ, tạo hạn mức, thử hạ hạn mức không hợp lệ, duyệt cấp cao/ngân sách, kiểm tra quyền xuất và nhật ký |
| Admin hệ thống | CPU/RAM, tenant/user/chính sách/thông báo, nhật ký metadata; không truy cập API nghiệp vụ tenant hoặc payload trước/sau của tenant |

Kiểm thử tự động: pytest backend/mobile, PostgreSQL RAM, browser Edge ở 1440/390/320. QA có dữ liệu tổng hợp **chỉ trong RAM**, không ghi Supabase. Chưa nghiệm thu Storage/Auth/Supabase thật sau migration.

## Chưa Hoàn Tất

Không coi đây là tuyên bố web đã giống prototype từng chi tiết hoặc chỉ còn AI:

- AI còn để sau: hiểu brief, tìm theo ngữ nghĩa, PP/CES/PF/Fit thiếu đầu vào mô hình, giải thích, dự báo, tối ưu phương án, bộ nhớ doanh nghiệp và quản lý train/model.
- Từ `015` có [Admin nhập JSON Apify](KOC_DATA_IMPORT.md); từ `016` có [quét trực tiếp username](KOC_SCANS.md) với cấu hình token/chi phí, xem trước/xác nhận và snapshot. Chưa có lịch đồng bộ nền, nhập bình luận hoặc quy trình cấp quyền dataset train. ER nguồn ở danh mục vẫn được phân biệt với ER trung vị ở hồ sơ, xem [quy ước chỉ số](KOC_METRICS.md).
- MFA thật và quản lý/thu hồi từng phiên thiết bị chưa tích hợp. Không biến toggle mô phỏng trong HTML thành tính năng bảo mật giả.
- Chữ ký số, chuyển khoản ngân hàng, gửi email/SMS nhắc việc và backup/khôi phục hạ tầng cần nhà cung cấp/cấu hình và kiểm thử tích hợp riêng. Đã ký/đã chi hiện là ghi nhận thủ công có chứng từ.
- Worker đã có, nhưng lịch chạy tự động chưa cài. CPU/RAM đo máy API, không phải máy database Supabase. PDF vẫn qua hộp thoại in của trình duyệt.

Danh sách nghiệp vụ cũ đã có và giới hạn tổng thể: [WEB_PARITY.md](WEB_PARITY.md). Giữ các mục chưa hoàn tất trong checklist nghiệm thu, không đánh dấu xong chỉ vì màn hình đã có.
