# Không gian Marketing

[Vòng đời Marketing đã nối đầy đủ các chặng nghiệp vụ](MARKETING_LIFECYCLE.md): từ gợi ý AI và shortlist đến duyệt, nội dung, số đo, quyết toán, đóng chiến dịch và bộ nhớ. Tài liệu nêu các thao tác sử dụng, kiểm thử và giới hạn tích hợp.

Marketing đã thuộc doanh nghiệp dùng bố cục studio tại `/app`: điều hướng ngang trên máy tính, điều hướng dưới trên điện thoại, tài khoản/đăng xuất/sắc thái trong menu ảnh đại diện. Trang chủ công khai và đăng nhập/đăng ký không đổi.

Điều hướng chính gồm **Không gian của tôi / Chiến dịch / Khám phá KOC / Công cụ**. Công cụ gom 23 màn vào Lên kế hoạch, Tìm & chọn KOC, Hợp tác, Sản xuất nội dung và Đo lường; tìm được bằng tiếng Việt có/không dấu. Menu giữ ID chiến dịch khi đang làm trong một workflow, đóng bằng Escape và trả focus về nút mở. Mobile có đủ bốn lối đi, chuông thông báo ở header; đường dẫn của các màn bên trong được giữ nguyên.

## Phong cách giao diện

Chỉ thay đổi cách bố trí điều hướng, không thay bộ nhận diện của HTML gốc. Nội dung dùng chung màu nền, font Be Vietnam Pro/Bricolage Grotesque và các lớp `.card`, `.btn`, `.chip` trong `studio.css`: viền 3px, bóng lệch cứng, thẻ bo 22px, nút/nhãn tròn và các màu pastel gốc. Thanh ngang giữ màu tím đậm của sidebar cũ. Cách xem thẻ/danh sách/tiến trình, tất cả tab chi tiết và hộp thư đều theo cùng bộ nhận diện; không tạo bảng màu riêng trong `marketing.css`.

Các trang tham khảo Shopify Editions, Lando Norris, Siena Film và Lusion chỉ gợi ý cách dùng bộ sưu tập hình ảnh, bố cục ảnh lớn, kể chuyện bằng khung hình và tương tác nhẹ. Marketing bổ sung collage và góc cảm hứng ảnh/video trên trang cá nhân; không áp dụng bảng màu, typography hoặc shell mới từ các trang đó. Xem [MARKETING_HOME.md](MARKETING_HOME.md).

## Phạm vi hiện tại

- Không gian của bạn: việc cần làm, quá hạn, trong 7 ngày tới; có thu gọn/mở rộng danh sách. Nhiệm vụ lấy từ điều kiện được giao và nội dung chưa hoàn tất trong các chiến dịch mình phụ trách, loại chiến dịch đã kết thúc/từ chối.
- Chiến dịch: mặc định kệ trưng bày, chuyển sang thẻ chi tiết/danh sách/tiến trình/Gantt qua ô **Cách xem**. Tìm theo tên, nhóm trạng thái nhanh; bộ lọc trạng thái cụ thể/người phụ trách mở khi cần và có xóa bộ lọc. Kệ/thẻ/bảng/tiến trình dùng phân trang 12 dòng; Gantt dùng danh mục theo bộ lọc. KPI toàn doanh nghiệp nằm trong **Tổng quan danh mục** có thể mở rộng.
- Khi mở chiến dịch: tên thật là tiêu đề chính; đổi chiến dịch và sửa/nhân bản/tạo mới nằm trong menu ở đầu trang. Điều hướng gồm Bảng điều khiển, Kịch bản, Sẵn sàng triển khai và nhóm **Phê duyệt** chứa đủ Hồ sơ duyệt/Xin ngân sách & điều kiện/Trao đổi phê duyệt. Bảng điều khiển chỉ làm nổi bật giai đoạn hiện tại và một bước chuyển tiếp; các bước quay lại nằm trong Đổi giai đoạn, lộ trình 11 bước mở khi cần. Bốn mục Tổng quan/Ngân sách/Mục tiêu & KPI/Ghi chú & công việc dùng hàng gạch chân. Giữ nguyên quyền, xác nhận chuyển bước và chặn rời biểu mẫu chưa lưu.
- Chi tiết theo tab: Tổng quan, Brief, KOC, Nội dung, Ngân sách, Phê duyệt. Xem mốc công việc, brief/caption, yêu cầu ngân sách và hồ sơ/điều kiện đã có; hỗ trợ sao chép brief.
- Hộp thư riêng theo user/doanh nghiệp, cập nhật lại dữ liệu, đổi sắc thái và đăng xuất.
- Đường dẫn `#/campaigns/{uuid}/{tab}` giữ trang chi tiết khi tải lại, có thể dùng Back/Forward của trình duyệt.
- Menu Khám phá KOC: tìm/lọc/sắp xếp/phân trang từ `koc_profiles`, thẻ/bảng, so sánh tối đa 3 KOC và hồ sơ chi tiết. Tìm kiếm đã lưu chỉ là tùy chọn giao diện trong trình duyệt; tab CRM hiển thị quan hệ đã có, không giả làm watchlist cá nhân.
- Các nhóm chiến dịch/hợp tác/nội dung/kết quả có 24 màn con đọc Supabase: bảng điều khiển, kịch bản, checklist sẵn sàng, snapshot/SLA/câu hỏi, Shortlist/CRM, hồ sơ hợp tác, điều phối/giá/hợp đồng/chi, brief/board/tuân thủ/lịch tháng, số liệu/đánh giá/báo cáo/bộ nhớ và tài khoản.
- `#/new-campaign`: 5 bước như prototype. Có mẫu nội dung và nhân bản cấu hình từ chiến dịch; lưu bản nháp bằng API thật, không nhân bản KOC/hợp đồng/kết quả/phê duyệt. Dữ liệu khán giả/phân bổ được đặt trong `metadata.planning`, KPI được đánh dấu mục tiêu kế hoạch.
- `#/edit-campaign?campaign={uuid}`: dùng chung form 5 bước, nạp bản lưu và cho chủ chiến dịch sửa khi trạng thái là `draft`. Có nút bút chì tại thẻ/bảng/board, chi tiết và workbench; có lưu/hủy, cảnh báo chưa lưu khi đổi mục/Back/Forward/tải lại, giữ nội dung khi lỗi mạng. Hai tab sửa cùng bản ghi sẽ báo xung đột, không tự ghi đè; nút **Tải bản mới** yêu cầu xác nhận bỏ thay đổi trước khi nạp lại.
- Báo cáo CSV có UTF-8 BOM, escape dấu nháy và vô hiệu hóa công thức bảng tính; hỗ trợ xem trước. Không xuất khi cấu hình doanh nghiệp tắt xuất báo cáo. Không cộng dồn các lần nhập số liệu snapshot của cùng KOC.

**Nghiệp vụ thủ công đã nối FE/BE** qua các migration `006`–`014`: chiến dịch, shortlist/CRM, đàm phán/hợp đồng/thanh toán, nội dung/tuân thủ/lịch, nhập số liệu/đánh giá và xuất dữ liệu. Gửi duyệt/triển khai vẫn kiểm tra hồ sơ thật và quyền hiện hành. **Chưa ngang toàn bộ prototype:** báo cáo chưa đủ loại/phạm vi, chưa có AI/bộ nhớ doanh nghiệp thật và còn một số tương tác/tích hợp. Xem bảng đối chiếu hiện tại [MARKETING_AUDIT.md](MARKETING_AUDIT.md); không dùng bảng lịch sử trước `007` để kết luận các module thủ công vẫn chưa làm.

Quản lý Marketing, Quản trị doanh nghiệp và Admin hệ thống giữ nguyên shell hiện có, bao gồm Nhân sự/xét duyệt. Tài khoản tự đăng ký chưa được cấp doanh nghiệp tiếp tục vào luồng onboarding cũ.

## Dữ liệu và hình ảnh

Tạo/sửa bản nháp vẫn dùng schema cũ. **Nghiệp vụ Chiến dịch mới cần chạy `006_campaign_workflows.sql`** sau `001`, `003`, `004`; demo `005` vẫn dùng được. Xem [CAMPAIGN_WORKFLOWS.md](CAMPAIGN_WORKFLOWS.md). Mở Studio chỉ đọc; biểu mẫu/checklist mới ghi qua transaction/RPC. Không tạo/sửa KOC, dataset, kết quả đo lường hay AI output.

Ảnh thẻ và thumbnail hiện là **ảnh cảm hứng**, có nhãn/alt rõ ràng, phục vụ local từ kho ảnh đã có. Không phải ảnh sản phẩm chiến dịch, ảnh KOC được chọn hay nội dung đã thực hiện. Ghi nhận nguồn trong `apps/web/static/images/PHOTO_CREDITS.md`.

API Studio đọc/wizard yêu cầu phiên hợp lệ, role Marketing đang hoạt động và doanh nghiệp đang hoạt động. API workflow mới còn phục vụ Quản lý Marketing/Quản trị doanh nghiệp, với quyền riêng được kiểm tra trong database:

| API | Dữ liệu |
| --- | --- |
| `GET /api/v1/studio` | Doanh nghiệp, thương hiệu, 12 chiến dịch gần đây, công việc, 30 thông báo gần nhất |
| `GET /api/v1/studio/campaigns` | Danh sách có `search`, `status`, `owned`, `page`, `page_size` |
| `GET /api/v1/studio/campaigns/{uuid}` | Chi tiết và các bảng con của đúng chiến dịch/doanh nghiệp |
| `GET /api/v1/studio/workbench?campaign_id={uuid}` | Các bảng nghiệp vụ của chiến dịch được phép xem, thương hiệu, quy tắc, CRM và bộ nhớ doanh nghiệp |
| `GET /api/v1/studio/kocs` | Danh mục KOC toàn cục được cấp quyền đọc, bộ lọc và phân trang 12 dòng |
| `POST /api/v1/studio/campaigns` | Tạo bản nháp: ép owner/company từ phiên, kiểm tra thương hiệu, ngày, ngân sách; request UUID để thử lại không tạo trùng |
| `GET /api/v1/studio/campaigns/{uuid}/draft` | Nạp form sửa: chỉ chủ chiến dịch đang là Bản nháp, kèm phiên bản `updated_at` và thương hiệu trong cùng doanh nghiệp |
| `PUT /api/v1/studio/campaigns/{uuid}` | Lưu kế hoạch có `expected_updated_at`; UPDATE kiểm tra đồng thời company/id/owner/status/version, không nhận trường đặc quyền |
| `GET /api/v1/studio/portfolio` | KPI toàn danh mục và sức khỏe từng chiến dịch, không chỉ 12 dòng gần nhất |
| `GET /api/v1/studio/campaigns/{uuid}/workflow` | Dữ liệu thao tác, tài chính, kiểm tra sẵn sàng, snapshot xem trước và lịch sử |
| `POST /api/v1/studio/campaigns/{uuid}/commands` | Lệnh có whitelist, CSRF, UUID chống trùng, phiên bản và transaction; không cho tự duyệt/vượt bước |

Truy vấn dùng JWT của người gọi, không dùng service key. Bảng tenant luôn có điều kiện company; bảng con của hợp đồng/chi/tuân thủ/quyết định còn được lọc qua ID cha đã xác minh. Danh mục KOC toàn cục chỉ được đọc; không trả tài khoản hay giấy tờ pháp lý của doanh nghiệp khác. ID chiến dịch không tồn tại/khác doanh nghiệp trả 404. POST/PUT có CSRF, giới hạn tần suất, whitelist dữ liệu; không cho client gán role/owner/company/trạng thái duyệt/AI output.

Lưu sửa giữ metadata/KPI ngoài các trường của form, bao gồm nhãn demo/loại khỏi training. Chỉ cập nhật một bản ghi `campaigns`, không sửa dữ liệu con hay snapshot duyệt. `updated_at` và trigger sẵn có ở `001` làm khóa kiểm tra phiên bản. Nếu bị đổi chủ/trạng thái/phiên bản giữa lúc đọc và ghi, UPDATE không khớp và trả 409. Chỉ `draft` được sửa; `planning`, `revision_required`, đang chờ duyệt hay đã duyệt đều không được sửa qua API này.

Bản nháp cũ thiếu sản phẩm/ngành/thời gian cần được điền đủ trước khi lưu. Giá trị mục tiêu/phong cách cũ vẫn xuất hiện trên form. Nếu chưa có tỷ lệ KOC/nội dung trong metadata, mặc định giữ dự phòng cũ và không tự thêm tỷ lệ suy đoán. Bật **Cập nhật phân bổ ngân sách** để đặt lại; nếu đổi tổng ngân sách thì bắt buộc cập nhật phân bổ. Tiền dự phòng được làm tròn 2 chữ số theo kiểu HALF_UP như PostgreSQL.

Danh sách việc hiện lấy tối đa 50 điều kiện mở và 50 nội dung chưa xong, ưu tiên hạn gần nhất. Chưa có hàng đợi công việc phân trang riêng cho khối lượng lớn. Số chưa đọc trên chuông phản ánh các thông báo trong danh sách gần nhất, chưa phải tổng toàn bộ lịch sử.

Workbench cũ nạp tối đa 200 chiến dịch vào bộ chọn và tối đa 500 bản ghi/bảng con, theo ngày tạo/ID; nếu bị giới hạn sẽ báo rõ trên màn hình. Chọn chiến dịch bằng deep link vẫn kiểm tra riêng cả khi không nằm trong 200 bản ghi. Màn workflow bổ sung dữ liệu đầy đủ của chiến dịch và 100 thao tác audit gần nhất. Danh sách chính/KOC phân trang ở server; Gantt dùng danh mục phù hợp bộ lọc; KPI danh mục tính toàn tenant. Có in/PDF qua trình duyệt, chưa có bộ 12 báo cáo tương đương prototype.

## Mã nguồn và kiểm thử

- Shell: `apps/web/templates/shared/marketing_shell.html`; chọn shell theo role/company trong `workspace.html`.
- Ảnh/video cảm hứng: `static/js/marketing/inspiration.js`, `static/css/marketing-inspiration.css`; dùng component và màu gốc. Nguồn media trong `static/images/PHOTO_CREDITS.md`.
- Kệ và cách bố trí: `static/js/marketing/campaign-shelf.js`, `static/js/marketing/campaign-cover-art.js`, `static/css/campaign-shelf.css`, `static/js/marketing/tool-menu.js`, `static/css/marketing-workspace.css`; chỉ nạp cho shell Marketing. Bộ 16 tranh bìa, nguồn tạo và prompt trong `static/images/campaign-covers/README.md`; phân ảnh ưu tiên mẫu chưa dùng, lưu theo doanh nghiệp trên trình duyệt.
- Giao diện/tương tác: `marketing.css`, `marketing-workbench.css`, shell/router `marketing.js`; các module trong `static/js/marketing/` gồm điều hướng, component, wizard, workbench và nội dung từng nhóm.
- Backend: `apps/backend/app/modules/studio/`; API trong `api/routes.py`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.marketing_design_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.studio_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.marketing_workbench_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.campaign_edit_qa
node apps/backend/scripts/campaign_sql_qa.mjs
.\.venv\Scripts\python.exe -m apps.backend.scripts.campaign_workflow_qa
.\.venv\Scripts\python.exe -m apps.backend.scripts.browser_qa
```

Browser QA dùng Edge headless, server và fixtures riêng, không ghi vào Supabase thật. Ảnh ở `test-results/`. Kiểm thử bao gồm mobile/desktop, ảnh tải được, lọc/phân trang/chế độ xem, tab/đường dẫn, lỗi/rỗng, escape dữ liệu, phím điều hướng, logout và hồi quy các vai khác.
