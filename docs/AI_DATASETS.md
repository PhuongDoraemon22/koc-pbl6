# Chuẩn bị dataset AI

Admin hệ thống → **Dữ liệu AI**. Phạm vi đầu tiên là **phân loại ngành nội dung từ caption TikTok**; không huấn luyện model, không gọi Apify và không tự sinh điểm PP/CES/PF/Fit.

## Cài đặt

Database đã chạy tới `018`: chạy lần lượt [019_ai_dataset_workspace.sql](../database/supabase/019_ai_dataset_workspace.sql) rồi [020_ai_dataset_profile_labels.sql](../database/supabase/020_ai_dataset_profile_labels.sql) trong Supabase SQL Editor, sau đó nạp lại backend và `/app`. Nếu đã chạy `019`, chỉ chạy thêm `020`. Không chạy lại schema hoặc seed. Migration thêm các bảng snapshot, mẫu và lịch sử thao tác, rồi bật tự điền nhãn; không sửa cờ loại trừ của nguồn gốc. Chưa tự áp dụng lên Supabase thật.

## Luồng sử dụng

1. **Kiểm tra dữ liệu**: chọn lịch sử 90/180/365 ngày. Số tổng chất lượng thuộc toàn kho theo cửa sổ ngày; tìm tên/tài khoản chỉ lọc danh sách KOC. Caption hợp lệ về kỹ thuật chưa đồng nghĩa được phép train.
2. Chọn tối đa **50 KOC** có caption hợp lệ; có thể chọn qua nhiều trang. Ngành có sẵn trong hồ sơ hiển thị ngay ở danh sách và phần xem trước. Đặt tên, phiên bản `v1`, `v2`…; mặc định hệ thống tự tạo bộ ngành từ các hồ sơ được dùng, không cần nhập lại. Có thể mở **Bộ nhãn tùy chỉnh** để nhập 1–20 ngành thay thế. Mỗi Admin có tên/phiên bản riêng; không ghi đè phiên bản cũ.

   Danh sách **Chọn nguồn KOC** mặc định 10 KOC/trang, có lựa chọn **KOC mỗi trang: 10/20**, khoảng KOC đang xem và **Trang x/y**. Nút **Trước/Sau** chỉ vô hiệu ở đầu/cuối hoặc khi không có trang khác. Các KOC đã chọn, tên/phiên bản và bộ nhãn đang nhập được giữ khi chuyển trang, đổi kích thước trang hoặc tìm kiếm; đổi cửa sổ lịch sử sẽ xóa lựa chọn KOC để kiểm tra lại nguồn. Tìm kiếm/đổi kích thước trang về trang 1. Backend dùng lại RPC khối 20 KOC, không cần migration mới.
3. **Tạo bản chụp dataset**: sao chép tối đa **1.000 caption khác nhau** vào bản nháp, đồng thời điền nhãn theo **ngành đầu tiên trong hồ sơ KOC** nếu khớp bộ nhãn (chuẩn hóa Unicode, khoảng trắng đầu/cuối và hoa/thường, không đoán ngành đồng nghĩa). Nếu hồ sơ thiếu ngành hoặc ngành không thuộc bộ nhãn thì mẫu để trống. Vượt trần thì từ chối và yêu cầu thu hẹp, không âm thầm cắt mẫu. Bản nháp một ngành/ít dữ liệu vẫn được lưu; không có ngành hợp lệ hoặc vượt 20 ngành thì cần bổ sung hồ sơ hoặc dùng bộ nhãn tùy chỉnh.
4. Đọc caption, xem bài nguồn, **giữ nhãn nếu đúng, đổi nhãn hoặc loại mẫu**, rồi **Lưu và xác nhận trang này**. Mỗi trang 25 mẫu; giữ nguyên nhãn cũng được xác nhận cùng trang, không phải chọn lại từng mẫu. Nhãn tự điền có trạng thái **Tự điền · Chờ kiểm tra** và chưa được tính là đã kiểm tra. Có số mẫu đã kiểm tra/còn lại; chỉ duyệt khi mọi mẫu giữ lại đã được xác nhận. Khi lỗi, giữ nội dung đang nhập; rời màn hình có xác nhận nếu chưa lưu.
5. **Duyệt phiên bản**: ghi cơ sở quyền sử dụng, mã tài liệu đối chiếu và xác nhận đã kiểm tra quyền/nhãn. Xác nhận này là ghi nhận của Admin, không phải hệ thống xác minh pháp lý. Chỉ áp dụng cho các mẫu giữ lại của đúng phiên bản này; không cấp quyền cho nguồn, các lượt thu thập tương lai hay mục đích khác.
6. Sau duyệt, **Xuất JSONL đã duyệt**. Caption, nhãn, trạng thái loại và cách chia tập được khóa. Muốn thay đổi thì tạo phiên bản mới. **Thu hồi dataset** chặn các lần xuất tiếp theo; tệp đã tải xuống cần được quản lý và thu hồi riêng.

## Điều kiện và dữ liệu

- Nguồn: `koc_posts` (`015`) và `koc_content_history` (`018`). Gộp cùng KOC/mã bài, chọn bản quan sát mới nhất không vượt hiện tại. Không lấy hồ sơ chưa duyệt trong hàng đợi, dữ liệu riêng doanh nghiệp, ảnh bìa trang trí, fixture hoặc seed nghiệp vụ.
- Loại hồ sơ/bài có dấu `is_demo`, bài sai thời gian, link nguồn không khớp mã bài và caption dưới 10/trên 10.000 ký tự. Caption trùng sau chuẩn hóa Unicode NFC, chữ thường và khoảng trắng chỉ giữ một mẫu, kể cả khác KOC. Không điền 0 vào dữ liệu thiếu.
- Bình luận chỉ thống kê mẫu quan sát theo mã bình luận/KOC trong cửa sổ ngày; chưa phải dataset cảm xúc, không được diễn giải là toàn bộ bình luận hay toàn bộ khán giả.
- Snapshot lưu caption, UUID KOC, mã bài, bảng/ID nguồn, ID lượt nhập/thu thập, URL và các thời điểm. Không sao chép username người bình luận, audience suy diễn, doanh thu, giá booking hoặc số liệu chiến dịch.
- Chia tập `koc_group_v1` theo UUID KOC với thứ tự băm cố định, khoảng 70/15/15, có điều chỉnh cho nhóm nhỏ. Một KOC chỉ nằm trong một tập. Đây là cách kiểm tra khả năng tổng quát sang KOC khác cho tác vụ phân loại ngành, không phải phép chia theo thời gian cho dự báo ER/doanh thu sau này.
- Điều kiện duyệt tối thiểu: mọi mẫu giữ lại có nhãn **và được người dùng xác nhận**, ≥3 KOC, ≥2 lớp trong tập train, cả train/validation/test không trống. Nhãn tự điền chưa xác nhận không đủ điều kiện duyệt. Không bảo đảm đủ mẫu thống kê hoặc model sẽ tốt; cần kiểm tra phân bố lớp và đánh giá model ở bước tiếp theo. Loại mẫu có thể làm một tập trống và chặn duyệt.
- `020` chỉ thay cách tạo bản nháp mới và thống kê kiểm tra: không tự ghi nhãn vào phiên bản đã tạo, không đè nhãn đã sửa, không sửa bản đã duyệt/thu hồi. Ngành của hồ sơ thay đổi sau khi tạo không làm thay đổi nhãn hoặc bộ ngành đã chụp. Lượt tạo lại cùng request ID trả đúng bản chụp cũ.
- Snapshot nguồn và dữ liệu lúc duyệt có SHA-256. Nguồn đổi sau khi tạo không sửa dataset. `exclude_from_ai_training=true` ở dữ liệu gốc giữ nguyên; bản snapshot đã được duyệt là phạm vi sử dụng riêng, không phải cách tự bỏ cờ trên nguồn.

## Export và backend

`GET /api/v1/operations/ai-datasets/{uuid}/export` trả `application/x-ndjson`, tên tệp chỉ dùng UUID/phiên bản. Dòng đầu là `record_type="manifest"` với `dataset_id`, tên, phiên bản, task và snapshot digest; các dòng sau là `record_type="sample"` với `text`, `label`, `split`, `koc_id`, `id` và `source`. Text có xuống dòng được escape trong JSON, không biến thành dòng mẫu khác. Không xuất mẫu đã loại. [Pipeline train local](AI_TRAINING.md) kiểm tra dataset còn hiệu lực trước khi train và lưu model, giữ tập test tách khỏi huấn luyện; bản xuất cũ chưa có `dataset_id` cần truyền UUID qua CLI.

API/RPC kiểm tra Admin hệ thống còn hoạt động; danh sách/chi tiết/lệnh/export chỉ thấy dataset do chính Admin tạo. Các bảng và helper SQL không cho client hoặc service role đọc/ghi trực tiếp; backend dùng JWT người gọi. Lệnh có UUID chống gửi lại trùng, phiên bản `updated_at` chống ghi đè và transaction để tránh lưu dở. Tạo/gán nhãn/duyệt/thu hồi ghi audit log. Không có endpoint chạy train hoặc kích hoạt model trong đợt này.

Schema dùng `ai_datasets` làm registry; `ai_dataset_snapshots`, `ai_dataset_items`, `ai_dataset_commands` lưu dữ liệu bất biến, nhãn và lịch sử. Toàn bộ dữ liệu dataset nằm trong PostgreSQL, không tạo tệp nguồn tự động ở `data/`.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_ai_datasets.py apps/backend/tests/test_operations.py -q
node apps/backend/tests/ai_dataset_postgres.mjs
.\.venv\Scripts\python.exe -m apps.backend.scripts.ai_dataset_qa
```

Kiểm thử dùng dữ liệu tổng hợp trong PostgreSQL RAM và trình duyệt tạm, không ghi Supabase, không gọi provider hoặc tạo model. SQL kiểm tra nâng cấp giữ nguyên nhãn cũ, tự lấy bộ ngành, nhãn thiếu/ngoài bộ, khớp hoa/thường/khoảng trắng, bản nháp một ngành và retry khi nguồn đổi. Browser QA đi qua chọn nguồn, tự điền nhãn, giữ/sửa/loại mẫu trên hai trang, lỗi giữ form, xác nhận trước duyệt, tải JSONL không chứa mẫu loại, thu hồi, 1440/768/390/320 và ba sắc thái. Ảnh ở `test-results/ai-dataset-*.png`.
