# Đối chiếu Marketing với bản gốc — 27/10/2026

> Cập nhật 15/12/2026: xem [vòng đời Marketing hiện tại](MARKETING_LIFECYCLE.md). Đã train/kích hoạt AI trên Colab, nối gợi ý sang shortlist/kịch bản/bản nháp nội dung, thêm bốn báo cáo nghiệp vụ, mẫu lời mời và lịch tuần. Bảng bên dưới là lần đối chiếu lịch sử; các mục tương ứng không còn phản ánh trạng thái mới.

## Kết luận

Các nhóm chức năng chính vẫn có đường vào sau khi đổi bố cục. Nhiệm vụ, XP, KPI và hoạt động được đưa vào các phần mở rộng; Hợp tác/Nội dung/Kết quả nằm trong Công cụ. Không được hiểu việc đủ đường dẫn là đã ngang toàn bộ nghiệp vụ của bản gốc.

**Những phần chưa ngang bản gốc:** bộ báo cáo còn ít loại hơn và chủ yếu theo từng chiến dịch; chưa có bộ nhớ doanh nghiệp/đề xuất/dự báo AI thật; chưa có mẫu lời mời hợp tác trong sổ đàm phán; lịch chưa có cách xem tuần riêng; bảo mật và liên lạc bên ngoài còn các tích hợp chưa thực hiện.

Trong lần rà soát này đã khôi phục giao diện **hồ sơ hợp tác từng KOC qua bảy chặng**, thêm việc cần làm tiếp và lịch sử đề nghị giá. Báo cáo đã có biểu đồ chi phí/doanh thu KOC và phễu từ bản đo có nguồn. Các thao tác sửa/nhân bản được đưa trực tiếp lên kệ; có lối tắt mở lịch chiến dịch, breadcrumb và ghi nhớ phần mở rộng của trang cá nhân. Bộ nhận diện pastel, font, viền đậm và bóng lệch được giữ nguyên.

## Nguồn và cách kiểm tra

- Bản gốc thực sự có trong repo: [KOC.AI Studio — theo vai trò (v16).html](<../KOC.AI Studio — theo vai trò (v16).html>). Không coi tài liệu nhắc tới v17 là bằng chứng đã đọc được file v17.
- Chạy file gốc bằng Edge, sau khi toàn bộ script ghi đè đã thực thi; đọc `P`, menu Marketing cuối cùng `R.mk.nav`, các `HUB` và danh mục `REPS`. Đã ghi nhận **30 hàm render**, gồm một số màn cũ đã gộp, và **12 loại báo cáo**. Không chỉ đọc định nghĩa đầu file.
- Đối chiếu với router, render thực tế của `MarketingWorkbench`, `ManualWorkflows`, workspace KOC và API/RPC. Khi có `data.manual`, giao diện thủ công mới được ưu tiên; một chức năng còn trong renderer dự phòng không có nghĩa người dùng đang nhìn thấy nó.
- Script tái lập: `python -m apps.backend.scripts.marketing_prototype_audit`. Chi tiết trích xuất ở `test-results/marketing-prototype-audit.json`; chỉ đọc file prototype local.
- “Đã có” dưới đây là khả năng trong mã hiện tại. Nghiệp vụ vẫn phụ thuộc migration, dữ liệu, trạng thái và quyền; không khẳng định đã nghiệm thu toàn bộ trên Supabase đang triển khai.

## Chức năng theo từng màn

| Màn gốc | Đường vào hiện tại | Đã có | Còn thiếu hoặc khác đáng chú ý |
| --- | --- | --- | --- |
| `mhome` — Studio | Không gian của tôi | Lời chào, bốn nhịp, ý tưởng, hộp việc/lọc hạn, lịch, cảnh báo ẩn/khôi phục, XP, năm chặng, KPI có nguồn và hoạt động | XP/KPI nằm trong phần mở rộng, không bị xóa; nhớ lựa chọn mở trên trình duyệt theo tài khoản. Ảnh cảm hứng không phải ảnh KOC được thuê |
| `mkam` — Khám phá | Khám phá KOC → Tìm kiếm | Bộ lọc nhiều điều kiện, khán giả khi có dữ liệu, chip, thẻ/bảng, so sánh, bản đồ giá–ER, theo dõi/ẩn/tìm đã lưu, chọn nhiều | Chưa hiểu mô tả bằng lời, xếp hạng fit/tin cậy hoặc tạo đội hình bằng AI |
| `mkoc` — Hồ sơ KOC | Mở hồ sơ trong Khám phá | Các tab thông tin/kênh/khán giả/nội dung/hiệu quả/rủi ro/lịch sử; nguồn, ghi chú và quan hệ | Chưa có giải thích đề xuất, radar điểm AI hoặc KOC tương tự bằng mô hình |
| `mshort` — Shortlist | Khám phá KOC → Shortlist | Ba nhóm, thêm/gỡ/chuyển nhóm/kéo, thay dự phòng, sức khỏe và ngân sách; lệnh lưu có kiểm tra | Chưa có gợi ý thay thế hay tự bổ sung đội hình bằng AI |
| `mrel` — Quan hệ | Khám phá KOC → Quan hệ KOC | Board/danh sách/phễu, giai đoạn, phụ trách, sức khỏe, hẹn lại, lịch sử liên hệ và ghi chú | Chưa đồng bộ trao đổi thực tế từ email/Zalo/mạng xã hội |
| `mcl` — Danh sách chiến dịch | Chiến dịch | Tìm/lọc/nhóm/phân trang; kệ, thẻ, bảng, board và Gantt; sửa bản nháp, nhân bản, đổi lịch | Kệ là cách xem thêm. Gantt đổi lịch bằng form, chưa kéo thanh trực tiếp. KPI toàn danh mục mở ở Tổng quan danh mục |
| `mnew` — Tạo mới | Tạo chiến dịch | Năm bước, bốn mẫu, nhân bản cấu hình, lưu/hủy, kiểm tra xung đột và giữ thay đổi khi lỗi | Chưa phân tích brief bằng AI; chỉ chủ bản nháp được sửa |
| `mcd` — Bảng điều khiển | Mở bìa → Bảng điều khiển | Công việc, mốc, ghi chú, chi phí, mục tiêu/brief/KPI/lịch, sức khỏe, tiến độ KOC và lịch sử | Phần hỏi đáp và readiness có tab riêng. Không cho tự bỏ qua chặng thiếu hồ sơ |
| `mplan`, `mstr`, `msim` — Kịch bản/Chiến lược/Mô phỏng | Công cụ → Lên kế hoạch → Kịch bản | Gộp trong một workspace: ba phương án, chỉnh chiến lược, phân bổ, chi phí có nguồn, so sánh/what-if, chọn gửi duyệt | Chưa có dự báo hiệu quả, giải thích hay tối ưu bằng mô hình. Không xem ba tên cũ là ba tính năng bị xóa |
| `mpk` — Hồ sơ duyệt | Lên kế hoạch → Hồ sơ duyệt | Snapshot, gửi/rút/gửi lại, quyết định, SLA/nhắc, khác biệt sau duyệt và quyết định từng KOC theo quyền | Chưa so chuẩn doanh nghiệp bằng AI; lịch nhắc tự động trên máy triển khai cần kiểm tra riêng |
| `mbq` — Ngân sách/điều kiện | Lên kế hoạch → Xin ngân sách & điều kiện | Gửi/rút/xem phản hồi, điều kiện/giao việc/hạn/báo cáo, gắn nhóm ngân sách | Chưa gửi email/SMS từ các thao tác này |
| `mhs` — Hồ sơ hợp tác | Hợp tác → Hồ sơ hợp tác | **Đã khôi phục trong lần rà soát:** chọn từng KOC, bảy chặng, nguồn trạng thái thật, việc tiếp theo, phí/đã chi/còn lại, lịch sử đề nghị giá | Trước đó nhánh render thủ công chỉ hiển thị bảng gần giống Điều phối. Lịch sử mới là đề nghị giá đã ghi nhận, không phải hộp chat bên ngoài |
| `mco` — Điều phối | Hợp tác → Điều phối | Bảng giá, hợp đồng, nội dung, đã chi, liên hệ và rủi ro có người phụ trách | Không phải công cụ nhắn tin hàng loạt hoặc điều phối tự động bằng AI |
| `mnego` — Sổ đàm phán | Hợp tác → Đàm phán | Đề nghị hai bên, bàn giao/hạn/ghi chú, lịch sử và chốt phí có kiểm tra | **Thiếu mẫu lời mời và nút sao chép tin nhắn như gốc**; chưa gửi tin ra dịch vụ ngoài |
| `mct` — Hợp đồng | Hợp tác → Hợp đồng | Soạn/sửa/chuyển bước, quyền nội dung/thời hạn/độc quyền, tệp riêng tư và ghi nhận ký | Chưa ký số tự động; không có cách tự tăng phí theo điều khoản mô phỏng của prototype |
| `mpay` — Thanh toán | Hợp tác → Thanh toán | Các đợt chi, gửi duyệt/duyệt/xác nhận, hạn và điều kiện | Ghi nhận đã chi, chưa tích hợp chuyển khoản |
| `mbr` — Brief | Nội dung → Brief | Tạo/sửa, sao chép brief và ghi nhận đã gửi; thao tác hàng loạt qua board. Đã đưa lại nút sao chép vào nhánh thủ công đang sử dụng | Chưa tự sinh brief bằng AI; việc “đã gửi” là ghi nhận nghiệp vụ |
| `mcnt` — Bài đăng | Nội dung → Bài đăng | Board bốn cột với trạng thái cụ thể, tạo/sửa/giao, bulk gửi brief/nộp, lưu link bài | Không tự đăng bài lên nền tảng xã hội |
| `mcp` — Tuân thủ | Nội dung → Tuân thủ | Kiểm tra quy tắc, nộp kiểm tra, quyết định đạt/sửa/ngoại lệ theo quyền và ghi bằng chứng | Chưa kiểm duyệt bằng mô hình AI. Nút tự duyệt của bản demo không được cấp cho Marketing trái quyền |
| `mcal`, `mpost` — Lịch | Nội dung → Lịch triển khai; Lịch chiến dịch trong Công cụ | Tháng, KOC, mốc/hạn/đăng/brief/ký/kỳ đo; kéo lịch mở form, có thao tác thay thế trên mobile; Gantt toàn danh mục | **Chưa có cách xem tuần riêng** như phần lịch gốc; hoàn thành mốc ở Bảng điều khiển |
| `mres` — Kết quả | Kết quả → Tổng hợp | Nhập thủ công/CSV/XLSX, xem trước/lỗi theo dòng, nguồn/kỳ đo, ROAS/ROI và lịch sử | Chưa so dự đoán mô hình và đề nghị huấn luyện lại từ màn này |
| `mperf` — Số liệu KOC | Kết quả → Số liệu KOC | Nhập số liệu có nguồn, lịch sử bản đo, các thành phần tương tác/đơn/doanh thu | Không tự điền chỉ số còn thiếu, không cộng tất cả snapshot thành tổng |
| `mrv` — Đánh giá | Kết quả → Đánh giá KOC | Nội dung/đúng hạn/giao tiếp, quyết định hợp tác lại và đồng bộ CRM | Chưa có đội hình đề xuất cho lần sau bằng AI; chưa nhân bản điểm hiệu quả giả trong gốc |
| `mrep` — Báo cáo | Kết quả → Báo cáo | Sáu loại CSV/XLSX, in/PDF trình duyệt, xếp hạng doanh thu; **đã thêm biểu đồ chi phí/doanh thu và phễu theo bản đo thật** | **Chưa đủ 12 loại**, chưa có báo cáo tất cả chiến dịch tương đương gốc hoặc phần so dự đoán/nhận định AI |
| `mmem` — Bộ nhớ | Kết quả → Bộ nhớ doanh nghiệp | Có đường vào và trạng thái chưa có dữ liệu bộ nhớ AI xác thực | **Chưa có nội dung/tổng hợp/so chuẩn bộ nhớ AI thật**; màn rỗng không được tính là hoàn thành chức năng |
| `acct` — Tài khoản | Menu tài khoản | Thông tin, đổi mật khẩu sau xác thực lại, thu hồi phiên khác | Chưa MFA thật, chưa liệt kê/thu hồi từng thiết bị; toggle và danh sách thiết bị trong gốc là mô phỏng |
| `nt` — Thông báo | Chuông trên header; Công cụ → Thông báo | Thông báo cá nhân/role/nền tảng, read receipt, hộp việc và cảnh báo liên quan | Không phải đồng bộ email/SMS/Zalo; worker nhắc có mã nguồn nhưng lịch triển khai cần nghiệm thu |

## Báo cáo: chênh lệch cụ thể

Bản gốc cuối cùng có 12 loại dưới đây; web hiện xuất sáu bộ dữ liệu `actuals`, `performance`, `contracts`, `payments`, `content`, `reviews`, trong phạm vi một chiến dịch. Hai con số không có nghĩa là “đạt 50%”, vì một bộ dữ liệu có thể chứa trường của nhiều báo cáo gốc.

| Báo cáo gốc | Mức tương ứng trên web |
| --- | --- |
| Báo cáo chiến dịch | Có kết quả của chiến dịch đang chọn; chưa tổng hợp toàn danh mục tương đương |
| Báo cáo KOC | Có performance theo chiến dịch; chưa gộp một KOC qua nhiều chiến dịch |
| Chi tiết KOC và chiến dịch | Có các bản đo và thành phần tương tác; phạm vi theo chiến dịch |
| Báo cáo ngân sách | Có dữ kiện ngân sách/cam kết/chi phí trên màn; **chưa có tệp xuất riêng tương đương** |
| Dự đoán và thực tế | **Chưa có dự đoán mô hình thật** |
| Hợp đồng và quyền sử dụng | Có tệp hợp đồng nhưng **chưa đầy đủ cột quyền kênh/độc quyền/hết hạn** như gốc |
| Tuân thủ nội dung | Có xuất nội dung/trạng thái; **chưa có tệp riêng từng kiểm tra tuân thủ** |
| Sổ đàm phán | Có lịch sử trong ứng dụng; **chưa có tệp xuất riêng** |
| Hồ sơ phê duyệt | Có snapshot/hồ sơ trong ứng dụng; **chưa có tệp xuất riêng** |
| Thanh toán KOC | Có xuất các đợt chi |
| Đánh giá KOC | Có ba tiêu chí, quyết định và ghi chú; chưa có điểm AI hoặc điểm suy diễn của gốc |
| Kỳ vọng và thực tế theo KOC | **Chưa có bộ chỉ tiêu/kỳ vọng theo từng KOC tương đương**; không phân bổ mục tiêu bằng tỷ lệ phí giả |

## Thứ tự bổ sung hợp lý

1. Các báo cáo thủ công còn thiếu: ngân sách, tuân thủ, đàm phán, hồ sơ duyệt; bổ sung cột quyền sử dụng và phạm vi nhiều chiến dịch với kiểm tra quyền hiện có.
2. Mẫu lời mời chỉ sao chép, cách xem lịch tuần và các lối đi ngắn còn thiếu; không tự gửi tin cho KOC.
3. Bộ nhớ/fit/gợi ý/dự báo khi có dữ liệu và mô hình được nghiệm thu; phần này không được thay bằng số mô phỏng.
4. MFA, quản lý từng thiết bị và các tích hợp ngoài ứng dụng là công việc riêng.

## Kiểm tra và giới hạn kết luận

- `marketing_design_qa`: nhận diện so với prototype, 6 độ rộng, 23 đường dẫn công cụ, kệ/lọc/phân trang/sửa/nhân bản, lối tắt Gantt, ghi nhớ phần mở rộng, hồ sơ bảy chặng và biểu đồ theo dữ liệu thử.
- `marketing_report_visuals.mjs`, `marketing_dossiers.mjs`: phân biệt 0/chưa có, chọn bản đo mới nhất có nguồn, không cộng trùng, nguồn gốc trạng thái, đường đi tiếp, escape dữ liệu và trạng thái rỗng.
- QA nghiệp vụ bốn vai trò và workflow dùng PostgreSQL trong RAM. Không ghi dữ liệu thử vào Supabase hoặc pipeline train.
- Việc mở được màn, unit test hoặc fixtures không chứng minh AI đã hoạt động, Storage/Auth đã nghiệm thu ở môi trường triển khai, hay toàn bộ chi tiết đã ngang 1:1 với prototype.
