# Web 4 vai trò: nghiệp vụ thủ công trước AI

Nguồn đối chiếu: `KOC.AI Studio — theo vai trò (v16).html`, bao gồm các phần ghi đè/hub ở cuối file. Giữ tiếng Việt, màu pastel, viền và bóng đậm của thiết kế gốc; không nhúng prototype vào web thật.

Lần rà soát v17/SRS v0.1 tiếp theo và các thay đổi không AI nằm tại [BUSINESS_COMPLETION.md](BUSINESS_COMPLETION.md). Tài liệu này giữ lại bảng nghiệp vụ nền từ các đợt trước.

## Cài đặt phần bổ sung

Nếu đã chạy migration `006`, chỉ chạy lần lượt trong Supabase SQL Editor:

1. `database/supabase/007_role_workspaces.sql`
2. `database/supabase/008_manual_business_workflows.sql`
3. `database/supabase/009_marketing_home.sql` cho trang Không gian của tôi của Marketing.
4. `database/supabase/010_campaign_parity.sql` cho lần rà soát Chiến dịch: định hướng chiến lược, danh mục đầy đủ và readiness hiện tại.
5. `database/supabase/011_scenario_workbench.sql` cho [Kịch bản chỉnh trực tiếp](SCENARIO_WORKBENCH.md): ba phương án, chi phí có nguồn, so sánh, thử thay đổi và chọn gửi duyệt.
6. `database/supabase/012_koc_workspace.sql` cho [KOC theo HTML gốc](KOC_PARITY.md): lọc/hồ sơ/so sánh nâng cao, nhiều KOC, shortlist và CRM có lịch sử.
7. `database/supabase/013_koc_metrics.sql` cho [bộ tính chỉ số SRS v0.1](KOC_METRICS.md): ER trung vị, AF và cấu trúc PP/CES/PF/Fit. Giữ nguyên toàn bộ quyền/luồng duyệt hiện tại; không train hoặc tạo điểm AI thay thế.
8. `database/supabase/014_business_completion.sql` cho [các phần còn thiếu không AI](BUSINESS_COMPLETION.md): nhập/xuất Excel, chỉ số kinh doanh, lịch và bulk nội dung, kiểm tra ngân sách nhóm, đối thủ, rủi ro, nhật ký và nhắc việc.
9. `database/supabase/015_koc_data_import.sql` cho [nhập nguồn KOC](KOC_DATA_IMPORT.md): Admin tải JSON Apify, kiểm tra/xác nhận, giữ snapshot/nguồn và mở hồ sơ thật ở Marketing. Không chạy crawler hoặc tự train AI.

Không chạy lại `001`/`003`/`004`/`005`, không chạy `002`. Không chạy lại `006` sau `008`, hoặc `007`/`008` sau `012`: các file cũ có thể ghi đè bộ điều phối/bộ lọc mới. Các migration `007` → `012` có thể chạy lại theo đúng thứ tự, không seed KOC hoặc AI output.

`007` tạo cấu hình nền tảng, workspace theo quyền, read receipt cá nhân, theo dõi KOC, bộ lọc đã lưu, hạn mức kế hoạch theo nhóm và bucket **private** `business-private`. `008` bổ sung thao tác thủ công, tệp chiến dịch, đánh giá hợp tác và báo cáo tuần. Không có key hay mật khẩu trong SQL. Chưa tự áp dụng lên Supabase thật.

Chạy backend như cũ, mở `http://127.0.0.1:8000/app`, đăng nhập từng vai trò. Asset được tải bằng cơ chế version hiện có; khi còn tab cũ, tải lại trang.

## Đối chiếu theo vai trò

| Vai trò / màn gốc | Web đã nối FE và BE |
| --- | --- |
| Marketing `mhome`, `nt` | [Dashboard cá nhân theo bản gốc](MARKETING_HOME.md): chọn nhịp, Kốc, XP/cấp độ, năm nhiệm vụ, ý tưởng viết sẵn, hộp việc/SLA/phản hồi ngân sách, KPI có nguồn/biểu đồ, lịch/hoạt động/chiến dịch gần đây; cảnh báo ẩn/khôi phục, thông báo theo cá nhân/role/nền tảng và read receipt |
| Marketing `mkam`, `mkoc`, `mshort`, `mrel` | [Rà soát KOC](KOC_PARITY.md): bộ lọc nhiều điều kiện/khán giả có dữ liệu, thống kê toàn kết quả, thẻ/bảng, hồ sơ chia tab, so sánh/bản đồ giá-ER; theo dõi/ẩn/ghi chú/bộ lọc cá nhân; chọn nhiều, shortlist ba nhóm/sức khỏe/đổi nhóm/thay dự phòng; CRM board/danh sách/phễu, phụ trách/sức khỏe/lịch hẹn/sự kiện liên hệ |
| Marketing `mcl`, `mnew`, `mcd`, `mplan`, `mpk`, `mbq` | [Rà soát Chiến dịch](CAMPAIGN_PARITY.md): thống nhất workspace có thao tác, nhóm trạng thái phía server, nhân bản/bốn mẫu, Gantt toàn danh mục có đổi lịch, sức khỏe/tiến độ KOC/KPI, checklist có đường xử lý và kiểm tra BE hiện tại, chỉnh chiến lược, quy trình duyệt; giữ các giao dịch của `006`/`008` |
| Marketing `mhs`, `mco`, `mnego` | Hồ sơ/điều phối theo KOC, sổ đề nghị giá hai bên và chốt phí; kiểm tra quyền và ngân sách trước ghi |
| Marketing `mct`, `mpay` | Soạn/sửa/gửi/ghi nhận ký hợp đồng, bàn giao và quyền sử dụng; liên kết HTTPS hoặc tệp riêng tư; tạo đợt chi/gửi duyệt/xác nhận đã chi; kiểm tra hợp đồng, ngưỡng, tổng đợt chi và điều kiện đợt cuối |
| Marketing `mbr`, `mcnt`, `mcp`, `mpost` | Tạo/sửa brief/caption/lịch/nền tảng, giao KOC hoặc để chưa giao; ghi đã gửi brief; board trạng thái; nộp kiểm tra; kiểm tra từ khóa/công bố hợp tác và xác nhận thủ công; người duyệt quyết định đạt/cần sửa/ngoại lệ; ghi link đã đăng khi đủ trạng thái |
| Marketing `mres`, `mperf`, `mrv`, `mrep` | Nhập kết quả và số liệu KOC có nguồn/kỳ đo; lưu lần nhập mới, không ghi đè lịch sử; ba tiêu chí đánh giá và quyết định hợp tác lại, đồng bộ CRM; ROAS từ số thật, báo cáo CSV sáu loại và bản in/PDF qua trình duyệt |
| Quản lý `gq`, `ghist`, `gpay`, `gdrift`, `gsla` | Duyệt cấp 1 và ngân sách theo quyền của `006`; toàn bộ chiến dịch và màn Marketing chỉ xem; duyệt chi/nội dung; duyệt từng KOC/yêu cầu thay/duyệt một phần; không cho duyệt toàn bộ khi còn yêu cầu thay; phát hiện drift và yêu cầu gửi duyệt lại; SLA và ủy quyền |
| Quản lý `grisk`, `gperf`, `gwk` | Giao người/hạn rủi ro, Marketing báo cáo, người duyệt xác nhận/mở lại; bằng chứng gốc không xóa; xem kết quả thực tế; báo cáo tuần theo ngày quyết định/ngày chi và bản đo trọn kỳ tuần |
| Quản trị doanh nghiệp `dorg`, `dbr`, `demp`, `dperm` | Sửa thông tin hiển thị, thương hiệu/màu/giọng điệu/từ khóa; giữ mời thành viên `004`; thêm đổi vai trò Marketing/Quản lý và khóa/mở khóa, không tự nâng lên Admin; ma trận quyền |
| Quản trị doanh nghiệp `dleg`, `dbud`, `drules`, `dap`, `dlog` | Nộp bản giấy tờ mới để Admin đối chiếu, đọc trạng thái/tệp/lý do; hạn mức **kế hoạch** theo nhóm; cấu hình ngưỡng/SLA/cảnh báo/xuất báo cáo; ủy quyền cấp cao; duyệt cấp cao và ngân sách; nhật ký |
| Admin `sreg`, `sdoc`, `sten`, `susr` | Giữ xét duyệt đăng ký `003`; đối chiếu giấy tờ cập nhật; danh sách tenant/user có tìm kiếm, khóa/mở theo quyền; không khóa chính mình hay dùng API nghiệp vụ của doanh nghiệp |
| Admin `scfg`, `sbc`, `shl`, `slog` | Chính sách công bố/lý do từ chối/xuất dữ liệu, thông báo có thời gian hiệu lực cho các vai trò; trạng thái API/database và số đếm thật; nhật ký hệ thống |
| Chung `acct` | Đổi mật khẩu qua Supabase Auth sau xác thực lại, thu hồi phiên khác và thay session cookie/CSRF hiện tại; không lưu mật khẩu và không giả danh sách thiết bị |

## Quy tắc dữ liệu và giao dịch

- Không cần train AI để thực hiện nghiệp vụ thủ công với KOC **đã có dữ liệu thật**. Khi kho KOC trống, tạo kế hoạch/brief chưa giao vẫn được; chọn KOC, hợp đồng và thanh toán sẽ chờ hồ sơ thật. Không tạo KOC thay thế.
- API xác thực cookie/CSRF, dùng JWT của người gọi khi gọi RPC. SQL kiểm tra lại role, tenant, chủ chiến dịch, trạng thái, UUID liên kết, phiên bản và payload, kể cả khi gọi trực tiếp Supabase.
- Mã request giữ nguyên khi thử lại sau mất mạng; một request không tạo trùng nghiệp vụ. Khi xung đột phiên bản, form còn nguyên để người dùng tải bản mới.
- Những bảng nghiệp vụ được bảo vệ khỏi ghi trực tiếp bằng role `authenticated`; ghi qua hàm có kiểm tra quyền. Không mở RPC nội bộ/service-role cho frontend.
- Số liệu là các bản đo có nguồn và khoảng ngày, không được cộng tất cả snapshot như các giao dịch độc lập. Báo cáo tuần chỉ dùng bản mới nhất của mỗi chiến dịch có đúng kỳ tuần; không chia số liệu hai ngày/tháng thành cả tuần bằng ước lượng.
- Đã chi là xác nhận thủ công, không phải tích hợp chuyển khoản. Đã ký là ghi nhận người dùng kèm chứng từ, không phải chữ ký số hay xác minh pháp lý tự động.
- Hạn mức nhóm không tự đổi ngân sách chiến dịch. Từ `014`, có gắn nhóm và kiểm tra tổng giữ chỗ khi gửi duyệt/tăng ngân sách/đổi trạng thái. Nghiệp vụ duyệt vẫn giữ `006`/`008`.
- Tệp PDF/JPG/PNG tối đa 5 MB được kiểm tra chữ ký định dạng, upload vào bucket private, lưu đường dẫn server tạo; quyền xem kiểm tra lại trước khi cấp signed URL 60 giây. Giấy tờ đăng ký cũ tiếp tục dùng bucket xác minh cũ.
- Chính sách xuất bị tắt ở doanh nghiệp **hoặc** nền tảng thì endpoint CSV trả `403`; CSV vô hiệu hóa công thức bảng tính. Bản in/PDF hiện dùng trình duyệt.

## AI Để Sau

Không có API tạo dự đoán hoặc tạo dữ liệu train mới trong đợt này:

- Hiểu brief/ngôn ngữ tự nhiên, gợi ý KOC, fit score, giải thích AI, KOC tương tự.
- Dự báo hiệu quả/độ tin cậy/rủi ro, tối ưu phương án bằng mô hình.
- Tuân thủ bằng AI, so chuẩn/bộ nhớ doanh nghiệp, học từ chiến dịch.
- Dataset/train/evaluation/model version/deployment/drift/retraining của Admin.

Rule từ khóa và checklist là kiểm tra thủ công/quy tắc, không gọi là kết quả AI. Không tự đưa số liệu nghiệp vụ/demo vào pipeline training.

## Giới hạn cần nghiệm thu tiếp

Đây là triển khai các **luồng nghiệp vụ thủ công** ở bảng trên, không phải tuyên bố mọi chi tiết tương tác của prototype đã giống 1:1. KOC đã có thao tác hàng loạt, kéo đổi nhóm shortlist có form xác nhận, kéo giai đoạn CRM và bộ lọc audience theo hợp đồng nguồn. `014` bổ sung kéo lịch nội dung, bulk brief/nộp bài và import; Gantt chiến dịch vẫn đổi lịch qua form. Giới hạn nguồn/AI/hồ sơ tại [KOC_PARITY.md](KOC_PARITY.md).

MFA thật, liệt kê/thu hồi từng thiết bị, chữ ký số, chuyển khoản, email/SMS và sao lưu chưa tích hợp. `014` đã có CPU/RAM máy API và worker nhắc trong ứng dụng, nhưng chưa cài cron/lịch chạy trên máy triển khai. Không mang các toggle/số liệu mô phỏng của HTML thành thông báo thành công giả. Thu hồi refresh session của Supabase không làm access JWT đã cấp hết hạn ngay; xem [Supabase sign out](https://supabase.com/docs/reference/python/auth-signout).

Chưa nghiệm thu upload/đổi mật khẩu/thu hồi phiên trên Supabase thật; Storage/Auth trong unit test được mock, SQL nghiệp vụ và UI đã chạy với PostgreSQL tạm. Team cần thử bằng file/tài khoản kiểm thử sau khi chạy migration, không dùng hồ sơ pháp lý thật cho lần thử đầu.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests apps/mobile/tests -q
.\.venv\Scripts\python.exe -m apps.backend.scripts.operations_qa
```

`operations_postgres.mjs` kiểm tra trên PostgreSQL tạm: tenant/role/state, từ chối tự duyệt kể cả khi đổi vai trò, không ẩn cam kết đã ký bằng đổi nhóm, tổng khoản chi, tuân thủ, snapshot tuần, read receipt cá nhân, khóa/mở, retry/version/khi đổi chính sách, review từng KOC, tài liệu, CRM không phụ thuộc chiến dịch, ẩn/khôi phục cảnh báo, định hướng chiến lược/readiness hiện tại và chống bypass ghi trực tiếp. Tất cả fixtures KOC/số liệu chỉ ở DB trong RAM, không đi vào Supabase.

Browser QA đi qua bốn role với FastAPI/RPC thật, kiểm tra tiếng Việt, XSS, form, dữ liệu sau lưu và màn 1440/390/320. Ảnh nằm ở `test-results/operations-*.png`. Không dùng số test để suy ra đã hoàn thành các mục giới hạn nêu trên.
