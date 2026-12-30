# Bộ dữ liệu mẫu nghiệp vụ (không giả lập KOC/AI)

## Chạy ngay với dự án hiện tại

1. Mở **Supabase → SQL Editor → New query**.
2. Chạy toàn bộ `database/supabase/005_seed_business_demo.sql`.
3. Tải lại web và đăng nhập bằng một trong bốn tài khoản demo đã tạo. Không cần thay `.env`, tạo lại tài khoản hay gõ từng bản ghi.

File tự tìm **Doanh nghiệp Demo PBL6** theo metadata và gắn đúng Marketing, Quản lý Marketing, Quản trị doanh nghiệp, Admin hệ thống của cùng đợt tạo tài khoản. Không hardcode email, mật khẩu hay UUID của project vào seed.

Nếu có nhiều doanh nghiệp demo do script tạo, điền UUID doanh nghiệp muốn dùng vào biến `v_company` ở đầu khối `do`. File từ chối doanh nghiệp thật, doanh nghiệp bị khóa hoặc thiếu các tài khoản demo đúng vai trò. Không tự đổi role, mật khẩu hoặc trạng thái tài khoản.

Dự án mới cần chạy `001_init_schema.sql` → `003_auth_onboarding.sql` → `004_member_invitations.sql`, cấu hình `.env`, chạy script tạo bốn tài khoản demo, sau đó mới chạy `005`. Không chạy lại schema cũ chỉ để nạp thêm dữ liệu.

**Không dùng `002_seed_demo.sql`:** đây là seed prototype cũ, có KOC giả, bộ nhớ ngành và metrics model giả. File `005` không đọc, chạy hay xóa dữ liệu từ file `002`; nếu trước đây đã chạy `002`, cần kiểm tra riêng nguồn gốc dữ liệu đó trước khi train.

## Dữ liệu mặc định

| Nhóm | Số bản ghi mẫu |
| --- | ---: |
| Thương hiệu tiếng Việt | 3 |
| Chiến dịch, đủ 14 trạng thái của schema | 14 |
| Mốc công việc | 42 |
| Phương án ngân sách do người dùng lập | 28 |
| Brief nội dung chưa giao KOC | 28 |
| Checklist kiểm tra nội dung đang chờ | 28 |
| Hồ sơ duyệt | 9 |
| Quyết định duyệt cấp 1/cấp cao | 11 |
| Câu hỏi duyệt | 9 |
| Điều kiện kèm theo | 9 |
| SLA | 9 |
| Đề nghị ngân sách: chờ/duyệt/từ chối/hủy | 5 |
| Ủy quyền: hiệu lực/hết hiệu lực | 2 |
| Cảnh báo quy trình nhiều trạng thái | 5 |
| Phân công xử lý cảnh báo | 4 |
| Tạm ẩn nhắc lịch nội bộ | 1 |
| Lời mời: 2 chờ, 1 hết hạn, 1 thu hồi, 1 đã nhận | 5 |
| Thông báo riêng cho bốn tài khoản demo | 12 |
| Lịch sử đăng ký doanh nghiệp demo đã được duyệt | 1 |
| Nhật ký import dữ liệu demo | 1 |

File giữ nguyên ngưỡng duyệt/cấu hình doanh nghiệp đã có. Các số đếm trên là số mẫu trên doanh nghiệp sạch; kết quả cuối file hiển thị tổng hiện có trong doanh nghiệp cho phần lớn bảng con, có thể bao gồm dữ liệu bạn tự thêm.

Tên và nội dung mẫu có `[DEMO]`. Dữ liệu có cột JSON thích hợp được gắn `is_demo`, `seed_tag`, `exclude_from_ai_training`; bảng không có metadata được nhận diện qua `company_id` và quan hệ cha/con. Công ty vẫn mang `metadata.is_demo = true` từ lúc tạo tài khoản.

## Phần không được tạo giả

- Không thêm/sửa hồ sơ KOC, thông tin kênh, follower, audience, engagement hoặc điểm phù hợp.
- Không thêm/sửa dataset, model, metrics, training run, prediction, sai lệch hay bộ nhớ ngành.
- Không tạo kết quả đo lường chiến dịch/KOC. `actual_revenue_million`, kết quả dự đoán trong scenario và `fit_score` của KOC đều không được bịa. KPI trong chiến dịch là **mục tiêu kế hoạch**, không phải kết quả đã đo.
- Không tạo tài khoản Auth, đổi mật khẩu, nâng quyền hoặc gửi email. Lời mời ở chế độ chia sẻ thủ công.
- Không tạo giấy tờ pháp lý, chữ ký, tệp hợp đồng, URL bài đăng hay chứng từ giả. `file_url`, `published_url` không trỏ đến tệp/link không tồn tại.
- Không tạo thông báo toàn hệ thống ảnh hưởng doanh nghiệp khác. Thông báo demo là thông báo riêng cho bốn tài khoản có sẵn.

Hồ sơ đăng ký mẫu chỉ là lịch sử bootstrap của doanh nghiệp đã hoạt động, có ghi rõ **không phải xác minh pháp lý**. Không thêm hồ sơ chờ duyệt vô chủ, vì backend cần người nộp đã xác minh email và giấy tờ thực tế để xét duyệt. Nếu chủ doanh nghiệp đã có hồ sơ đăng ký, hồ sơ đó được giữ nguyên.

## Tùy chọn: mô phỏng hợp tác với KOC thật đã có

Mặc định phần này bỏ qua vì hiện kho KOC chưa có dữ liệu thật. Bạn **không cần điền gì** để chạy toàn bộ các dữ liệu nghiệp vụ độc lập ở trên.

Sau khi team có hồ sơ KOC thật, có thể điền tối đa ba UUID KOC vào biến đầu file rồi chạy lại:

```sql
v_real_koc_ids uuid[] := array[
  'uuid-koc-that-thu-nhat'::uuid,
  'uuid-koc-that-thu-hai'::uuid
];
```

Thay các chuỗi minh họa bằng UUID thật có trong `public.koc_profiles`. Không để nguyên chuỗi ví dụ trên để chạy. ID trùng, không tồn tại hoặc đã được đánh dấu `is_demo = true` sẽ bị từ chối trước khi ghi dữ liệu. File không tự kiểm chứng xuất xứ KOC; team chịu trách nhiệm chọn hồ sơ đã thu thập/xác minh thật, không chọn các hồ sơ cũ từ seed `002`.

Với mỗi KOC được chọn, file bổ sung trong **doanh nghiệp demo**, gắn với chiến dịch demo đang chạy:

- 1 quan hệ CRM, 1 liên kết chiến dịch/KOC.
- 2 lượt đề nghị giá, 1 hợp đồng trạng thái minh họa (không có tệp ký).
- 1 brief nội dung đã giao, 1 lịch thanh toán dự kiến/chờ duyệt.
- 1 quyết định giữ KOC để thử giao diện duyệt.

Hồ sơ nguồn của KOC không thay đổi. Phí, lịch, trạng thái hợp đồng/quyết định ở đây là **nghiệp vụ demo**, không phải báo giá, phát ngôn, cam kết, chữ ký, thanh toán hay đánh giá thực tế của người đó. Không thực hiện chuyển tiền, gửi thư hoặc liên hệ KOC. Không đưa bất kỳ dữ liệu mô phỏng này vào AI.

## Hiểu đúng trạng thái mẫu

Các chiến dịch ở giai đoạn chạy/hoàn tất và hồ sơ đã duyệt giúp test bố cục, bộ lọc, dashboard, SLA và phân quyền. Chúng **không chứng minh** đã có KOC thật, hồ sơ đủ điều kiện hay chiến dịch thực sự diễn ra. Snapshot lưu `submission_readiness = illustrative_only_missing_real_koc_and_documents`; các quyết định cũng ghi rõ mô phỏng.

Brief mặc định chưa giao người, checklist ở trạng thái chờ. Snapshot duyệt là dữ liệu lịch sử cố định, không tự viết lại khi bạn thêm KOC tùy chọn về sau. Đối với nghiệp vụ chạy thật, cần dùng các API kiểm tra đầy đủ điều kiện theo SRS.

Nạp seed không triển khai thêm chức năng giao diện. Hiện bạn xem được các phần đã có như **Tổng quan**, **Thông báo**, **Nhân sự**, lịch sử hồ sơ ở **Admin hệ thống**. Menu chưa triển khai vẫn bị vô hiệu hóa; dữ liệu của chúng đã sẵn trong database để team làm FE/BE tiếp.

## Chạy lại và kiểm tra

Mọi nhóm dữ liệu có ID xác định theo doanh nghiệp và phiên bản seed. Script dùng transaction, khóa doanh nghiệp và `ON CONFLICT DO NOTHING`; không xóa, reset hay ghi đè dữ liệu hiện có. Nếu lỗi giữa chừng, transaction rollback, không giữ lại một nửa bộ dữ liệu.

Chạy lại không nhân đôi bản ghi, không xoay mã mời, không gia hạn lời mời cũ và không ghi đè tên/trạng thái đã chỉnh sửa. Các bảng con của chiến dịch đã seed được giữ nguyên, kể cả khi bạn chủ động xóa một mốc công việc; seed không tự khôi phục chúng. Nếu xóa hẳn một chiến dịch mẫu rồi chạy lại, chiến dịch đó có thể được tạo lại từ định nghĩa seed.

Ngày mẫu tính theo ngày chạy lần đầu. Chạy lại không tự dời lịch; lời mời hết hạn dùng nút **Cấp lại lời mời** trên web thay vì chạy seed để gia hạn.

Kiểm tra SQL cô lập (không ghi Supabase thật):

```powershell
npm install --prefix .local/frontend-tools --no-audit --no-fund @electric-sql/pglite prettier gsap
node apps/backend/scripts/business_seed_qa.mjs
```

Script chạy nguyên migration/schema và seed trên PGlite, kiểm tra số lượng, khóa ngoại, không trùng, bảo toàn sửa đổi, từ chối tenant thật, nhánh KOC tùy chọn và dữ liệu nguồn/AI không bị thay đổi. Các fixture Auth/Storage/KOC chỉ tồn tại trong database kiểm thử tạm; đây không phải dữ liệu thật để train.
