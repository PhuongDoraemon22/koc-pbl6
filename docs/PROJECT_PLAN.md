# KOC.AI - Plan tổng thể

## Tiến độ triển khai

- 15/12/2026: đã train ngành/cảm xúc thật trên Google Colab và kích hoạt trên Supabase. Đã nối các bước AI với [vòng đời Marketing](MARKETING_LIFECYCLE.md), kiểm thử tới đóng chiến dịch qua hai cấp duyệt, ba bài đăng và sáu khoản chi trong database tạm. Các dòng mốc cũ bên dưới về AI/chưa ghi dữ liệu được giữ làm lịch sử; xem tài liệu trạng thái hiện tại để nghiệm thu.

- Màu giao diện web 4 vai trò đã trở về mốc tích hợp mobile `b717100` (kèm bản sao lưu các thay đổi đang làm tại thời điểm tích hợp). Giữ bóng clay, hiệu ứng nổi/nhấn và các sửa bố cục, khoảng đệm, xuống dòng bảng, lịch/biểu đồ và tiêu đề hộp thoại hiện tại. `workspace-surfaces.css` chỉ bổ sung bố cục và độ nổi; màu lấy từ các stylesheet gốc.

- Đã tích hợp [mobile từ nhánh `appmobile`](https://github.com/pbl6-group/koc-ai-platform/commit/b717100c812ef0d9855fa0cab49355a191edee4e): mở rộng Kivy với giao diện clay, tạo/sửa chiến dịch, công việc/nội dung/kết quả, tìm KOC/shortlist, đàm phán/hợp đồng và luồng duyệt hồ sơ/ngân sách/thanh toán. Dùng các API và SQL nghiệp vụ hiện có; giữ các thay đổi AI/web đang làm. Hướng dẫn ở [README mobile](../apps/mobile/README.md), [KOC/hợp đồng](../apps/mobile/docs/MOBILE_KOC.md), [phê duyệt](../apps/mobile/docs/MOBILE_APPROVALS.md). Chưa build APK hoặc nghiệm thu trên Android/iOS thật.

- Đã bổ sung [chuẩn bị dataset AI](AI_DATASETS.md) qua migration `019`/`020` và [pipeline train phân loại ngành caption local](AI_TRAINING.md): xác minh bản đã duyệt bằng JWT Admin, TF-IDF + Logistic Regression, chọn cấu hình bằng validation, báo cáo test và artifact có phiên bản. Có lệnh kiểm thử dữ liệu tổng hợp tách riêng. Chưa tự kích hoạt model, ghi registry Supabase hoặc sinh điểm PP/CES/PF/Fit.

- Đã bổ sung [Tìm ứng viên theo từ khóa](KOC_DISCOVERY.md) trước bước quét: giữ danh sách riêng, gộp ID, nguồn video, chọn/bỏ qua và chuyển tối đa 2 tài khoản sang quét chi tiết có xác nhận tổng chi phí. Cần `017_koc_discovery.sql` sau `016`; chưa chạy SQL/provider thật. Giữ nguyên luồng duyệt, không tự tạo KOC/AI từ kết quả tìm kiếm.
- Đã bổ sung [quét TikTok từ @username/link hồ sơ](KOC_SCANS.md) cho Admin, có giới hạn chi phí/bài, tiến độ lưu DB, xem ER/AF thô, lý do thiếu đầu vào và xác nhận lô nhập. Cần `016_koc_scans.sql` sau `015` và cấu hình Apify backend; mặc định tắt. Chưa gọi provider trả phí hoặc chạy migration thật; không tự train, không cam kết thu đủ dữ liệu để có toàn bộ PP/CES/PF/Fit.
- Ưu tiên mới: **nguồn KOC thật → AI trước, Android sau**. Đã bổ sung luồng nhập JSON Apify qua Admin, xem trước/xác nhận, snapshot/nguồn/chống trùng và hồ sơ Marketing; cần `015_koc_data_import.sql` sau `014`, chưa áp dụng lên Supabase thật. Không tự chạy scraper trả phí hoặc train; dữ liệu nhập mặc định loại khỏi training đến khi có quy trình cho phép sử dụng. Xem [KOC_DATA_IMPORT.md](KOC_DATA_IMPORT.md).
- Đợt rà soát web v17/SRS v0.1: bổ sung import CSV/XLSX có xem trước, báo cáo Excel, chỉ số/attribution, lịch và bulk nội dung, kiểm tra hạn mức nhóm, đối thủ, nguồn rủi ro, nhật ký và worker nhắc việc. Cần `014_business_completion.sql` sau `013`; chưa chạy trên Supabase thật. Giữ luồng duyệt cũ và phong cách gốc. Xem [BUSINESS_COMPLETION.md](BUSINESS_COMPLETION.md) cho checklist bốn vai trò, cách chạy và phần chưa hoàn tất như MFA/quản lý phiên/tích hợp bên ngoài. AI vẫn làm cuối.
- Đã bổ sung [bộ tính chỉ số theo SRS v0.1](KOC_METRICS.md): ER trung vị, AF thô/cohort, hàm số học PP/CES/Fit và trọng số theo mục tiêu. Cần `013_koc_metrics.sql` sau `012`; chưa áp dụng lên Supabase thật. **Team chốt giữ nguyên toàn bộ luồng duyệt hiện tại**, không đổi theo phần quyền duyệt trong SRS mới. AI và điểm thiếu dữ liệu vẫn để sau.
- Đã bổ sung **KOC** theo HTML gốc: lọc nhiều điều kiện và thống kê toàn kết quả, hồ sơ chia tab, so sánh, chọn nhiều/theo dõi/ẩn/bộ lọc cá nhân, shortlist ba nhóm có sức khỏe/đổi nhóm/thay dự phòng và CRM board/danh sách/phễu/phụ trách/lịch sử liên hệ. Cần `012_koc_workspace.sql` sau `011`; chưa áp dụng lên Supabase thật. Xem [KOC_PARITY.md](KOC_PARITY.md) cho phần AI để sau, định dạng nguồn và giới hạn.
- Đã bổ sung riêng **Kịch bản chiến dịch** theo phần override cuối HTML gốc: chỉnh trực tiếp, ba phương án A/B/C, cơ cấu KOC/ngân sách/định dạng, kiểm tra shortlist, chi phí có nguồn, so sánh và thử thay đổi, tách phương án đang thử với phương án chọn gửi duyệt. Cần `011_scenario_workbench.sql` sau `010`; chưa tự áp dụng lên Supabase thật. Xem [SCENARIO_WORKBENCH.md](SCENARIO_WORKBENCH.md). Dự báo và tối ưu AI vẫn để cuối.
- Đã rà soát tiếp **Chiến dịch** theo HTML gốc: thống nhất màn thao tác, bổ sung sức khỏe/tiến độ KOC/KPI/checklist có đường xử lý, định hướng chiến lược, bốn mẫu và Gantt toàn danh mục có đổi lịch. Cần `010_campaign_parity.sql`; chưa áp dụng lên Supabase thật. Đối chiếu và phần còn thiếu tại [CAMPAIGN_PARITY.md](CAMPAIGN_PARITY.md).
- Đã bổ sung riêng **Không gian của tôi của Marketing** theo HTML gốc: chọn nhịp, Kốc nhắn bạn, XP/cấp độ, nhiệm vụ, ý tưởng viết sẵn, hộp việc, số liệu/biểu đồ có nguồn, lịch/hoạt động và cảnh báo. Cần chạy `009_marketing_home.sql` sau `008`; chưa áp dụng lên Supabase thật. Xem [MARKETING_HOME.md](MARKETING_HOME.md).
- Đã bổ sung FE/BE nghiệp vụ **không AI** cho cả 4 vai trò qua migration `007` và `008`: shortlist/CRM, đàm phán/hợp đồng/chi, nội dung/tuân thủ/lịch, số liệu/đánh giá/báo cáo, thương hiệu/nhân sự/quy tắc/pháp lý, tenant/user/chính sách/thông báo/nhật ký. Có đối chiếu, hướng dẫn chạy và giới hạn cụ thể tại [WEB_PARITY.md](WEB_PARITY.md). Chưa tự áp dụng hai migration mới lên Supabase thật.
- Nghiệm thu tiếp các luồng thủ công với Supabase theo thứ tự migration đến `015`; không chặn việc làm nghiệp vụ thủ công vì chưa train. Phần phụ thuộc KOC dùng hồ sơ thật qua luồng nhập mới, không seed thay thế.

- Đã có web tiếng Việt: trang chủ, đăng ký/đăng nhập, xác minh email, xét duyệt doanh nghiệp và tổng quan theo vai trò.
- Đã bổ sung **Nhân sự → Mời thành viên** cho Quản trị doanh nghiệp: danh sách thật, tìm kiếm/lọc/phân trang, tạo/cấp lại/thu hồi, chia sẻ link và nhận lời mời. Cần chạy migration `004` trên Supabase. SMTP mời thành viên là tùy chọn, mặc định không tự gửi email. Xem [MEMBERS_SETUP.md](MEMBERS_SETUP.md).
- Đã có seed nghiệp vụ `005_seed_business_demo.sql` cho doanh nghiệp/tài khoản demo: thương hiệu, chiến dịch, brief, duyệt, ngân sách, SLA, cảnh báo, thông báo, lời mời. Không tạo KOC, số đo hiệu quả hay dữ liệu AI giả; nhánh hợp tác chỉ chạy khi chỉ định KOC thật có sẵn. Xem [BUSINESS_DEMO_DATA.md](BUSINESS_DEMO_DATA.md).
- Marketing có shell Studio riêng, menu ngang và bộ nhận diện gốc; bổ sung 24 màn con cho KOC, chiến dịch, hợp tác, nội dung, kết quả và tài khoản. Có tìm/so sánh KOC thật, lịch tháng, xem trước/xuất CSV và wizard 5 bước lưu bản nháp chiến dịch. KOC/hợp tác/nội dung/kết quả phần lớn còn đọc dữ liệu. Xem [MARKETING_STUDIO.md](MARKETING_STUDIO.md).
- Đã lập [bảng đối chiếu Marketing với HTML gốc](MARKETING_PARITY.md): phân biệt có màn hình, có ghi dữ liệu và còn thiếu. Không coi số màn hình hoặc số test đã qua là bằng chứng hoàn thành toàn bộ nghiệp vụ.
- Đã nối FE/BE sửa bản nháp qua form 5 bước: chủ chiến dịch/trạng thái `draft`, kiểm tra phiên bản `updated_at` để chặn ghi đè, hủy/cảnh báo chưa lưu, giữ dữ liệu khi lỗi và bảo toàn metadata/KPI/dự phòng bản cũ. Không cần migration mới.
- Đã nối nghiệp vụ chiến dịch không phụ thuộc KOC/AI: danh mục/Gantt/KPI tổng, ghi chú, công việc/mốc, chi phí, mục tiêu/brief/lịch, checklist, tạo/chọn kịch bản, snapshot/gửi/rút/duyệt nhiều cấp/SLA, trao đổi, ngân sách và điều kiện. Quản lý/Quản trị doanh nghiệp có màn xử lý phía người duyệt. **Cần chạy migration `006_campaign_workflows.sql` trên Supabase**; chưa tự áp dụng lên dự án thật. Xem [CAMPAIGN_WORKFLOWS.md](CAMPAIGN_WORKFLOWS.md).
- Đã có mobile Python/Kivy MVP: đăng nhập, tìm/lọc/phân trang chiến dịch, chi tiết 4 tab, hộp thư/tài khoản; dùng chung session/CSRF/API. Đã kiểm thử native trên Windows, **chưa build APK/chạy Android**, chưa thao tác ghi/duyệt trên mobile và chưa lưu phiên bền. Xem [hướng dẫn mobile](../apps/mobile/README.md).
- Các bước sau nghiệm thu web: thu nguồn KOC có quyền sử dụng, kiểm tra độ bao phủ/nhãn và triển khai AI trước; sau đó build/thử trên Android rồi thêm thao tác ghi trên mobile. Shortlist và hợp tác thủ công đã có backend, chỉ cần dữ liệu KOC thật để vận hành.
- Chức năng ngoài phạm vi các module trên vẫn là kế hoạch, chưa đồng nghĩa đã triển khai.

## 1. Nhận xét nhanh prototype HTML

Prototype `KOC.AI Studio — theo vai trò (v16).html` làm tốt vai trò hình dung sản phẩm. Điểm mạnh nhất là nó không chỉ có màn hình đẹp, mà đã mô phỏng được luồng nghiệp vụ thật: tìm KOC, tạo chiến dịch, shortlist, đàm phán, hợp đồng, tuân thủ, gửi duyệt, duyệt nhiều cấp, SLA, xin ngân sách, báo cáo tuần, bộ nhớ doanh nghiệp và quản trị hệ thống.

Điểm nên giữ:

- Tách không gian theo vai trò, mỗi vai có "việc cần làm" riêng.
- AI luôn có lý do, độ tin cậy, cảnh báo và không tự quyết định thay con người.
- Hồ sơ duyệt là bản snapshot, có so chuẩn, rủi ro, ngân sách, KOC và lịch sử quyết định.
- Quản lý Marketing có dashboard ra quyết định rất rõ.
- Quản trị doanh nghiệp quản được người dùng, ngân sách, ngưỡng, thương hiệu và bộ nhớ AI.
- Admin hệ thống có sức khỏe hệ thống, tenant, người dùng, chính sách, thông báo và AI/model.

Điểm cần chỉnh khi code thật:

- Không bê nguyên menu prototype sang mobile. Mobile cần inbox việc cần làm, form ngắn và màn duyệt tối ưu cho một tay.
- Không để phân quyền chỉ nằm ở UI. Backend phải kiểm tra role cho mọi API.
- Prototype có thêm vai "Vận hành Dữ liệu & AI". Với yêu cầu 4 vai, nên gộp các chức năng data/model vào `Admin hệ thống`.
- Chia MVP theo vòng đời chiến dịch, không làm toàn bộ trang cùng lúc.
- Triển khai FE trước bằng dữ liệu giả; thống nhất cấu trúc dữ liệu cho từng màn hình để chốt API và đối chiếu schema trước khi làm BE.

## 2. Vai trò chính

| Vai trò | Trách nhiệm |
| --- | --- |
| Marketing | Tạo chiến dịch, tìm KOC, shortlist, đàm phán, hợp đồng, nội dung, gửi duyệt, nhập kết quả |
| Quản lý Marketing | Duyệt cấp 1, duyệt thanh toán/ngân sách, giao rủi ro, xem dashboard, báo cáo tuần |
| Quản trị doanh nghiệp | Quản lý nhân viên, thương hiệu, ngân sách, ngưỡng duyệt, duyệt cấp cao |
| Admin hệ thống | Quản lý tenant, tài khoản hệ thống, chính sách nền tảng, sức khỏe hệ thống, dữ liệu/model AI |

## 3. Kiến trúc đề xuất

```text
Mobile KivyMD  ─┐
Web Jinja/HTMX ─┼─> FastAPI Backend ──> Supabase PostgreSQL
AI jobs Python ─┘          │             Supabase Auth/Storage
                           └─> Model artifacts / training data
```

Chọn hướng này vì team muốn dùng Python cho backend, AI và app mobile. FE web phải tái hiện đúng prototype HTML hiện tại; mã triển khai chính thức được tổ chức thành template, component, CSS, JavaScript và lớp gọi API riêng.

### Chuẩn giao diện web

- Prototype HTML hiện tại là chuẩn nghiệm thu về bố cục, màu sắc, typography, menu, bảng, biểu mẫu, hộp thoại, các màn hình và luồng tương tác.
- Giữ đầy đủ chức năng hiện có và cách trình bày của prototype khi triển khai FE chính thức.
- Áp dụng yêu cầu 4 vai trò: các chức năng của "Vận hành Dữ liệu & AI" được bố trí trong Admin hệ thống, giữ đầy đủ màn hình và thao tác tương ứng.
- Triển khai từng nhóm màn hình trong cấu trúc sạch tại `apps/web`; dùng dữ liệu giả theo cấu trúc thống nhất trong giai đoạn FE, sau đó nối API backend.
- Kiểm tra từng màn hình và thao tác với prototype để nghiệm thu FE. Mobile dùng cùng nghiệp vụ và dữ liệu, với bố cục phù hợp điện thoại.

### Quy ước giao diện tiếng Việt

- Web và mobile mặc định dùng tiếng Việt, bao gồm đăng nhập, menu, nút, biểu mẫu, trạng thái, thông báo, lỗi xác thực và kết quả giải thích của AI.
- Giữ tên thương hiệu KOC.AI và thuật ngữ chuyên ngành quen thuộc như KOC, KPI, AI. Nhãn thao tác dùng tiếng Việt, ví dụ "Gửi duyệt", "Phê duyệt", "Từ chối", "Danh sách KOC đề xuất".
- Bốn vai trò hiển thị là Marketing, Quản lý Marketing, Quản trị doanh nghiệp và Admin hệ thống.
- Mã role, enum, tên bảng và API dùng tiếng Anh; lớp giao diện ánh xạ sang nhãn tiếng Việt, ví dụ `pending` thành "Chờ duyệt". Không hiển thị trực tiếp lỗi kỹ thuật từ Supabase/API.
- Dùng UTF-8, locale `vi-VN`, múi giờ hiển thị `Asia/Ho_Chi_Minh`, ngày dạng `dd/MM/yyyy` và tiền mặc định là VND. Timestamp trong database lưu có múi giờ, chuyển đổi khi hiển thị.
- Kiểm tra font hỗ trợ đầy đủ dấu tiếng Việt và nhãn dài trên cả web/mobile. Tập trung nhãn dùng chung để hai giao diện thống nhất cách gọi nghiệp vụ.

## 4. Module nghiệp vụ

1. Auth & RBAC: đăng nhập Supabase Auth, map user với role trong `profiles`, kiểm tra quyền ở backend.
2. Company & Brand: doanh nghiệp, thương hiệu, từ khóa cấm, hồ sơ pháp lý.
3. KOC CRM: hồ sơ KOC, kênh, audience, lịch sử liên hệ, stage quan hệ.
4. Campaign: tạo chiến dịch, mục tiêu, ngân sách, KPI, timeline.
5. Shortlist & Scenario: nhóm KOC chính/dự phòng/rủi ro, mô phỏng phương án.
6. Collaboration: đàm phán, offer, hợp đồng, quyền sử dụng nội dung, thanh toán.
7. Content & Compliance: brief, bài nộp, kiểm tra hashtag/claim/từ khóa cấm.
8. Approval: approval packet, duyệt cấp 1/cấp cao, duyệt từng KOC, câu hỏi, điều kiện kèm theo.
9. Budget & SLA: xin ngân sách, chuyển dự phòng, SLA, ủy quyền.
10. Risk & Alerts: cảnh báo rủi ro, giao người xử lý, xác nhận đóng.
11. Result & Report: nhập số liệu thật, ROAS, sai lệch dự báo, báo cáo tuần.
12. AI: đề xuất KOC, dự báo hiệu quả, kiểm tra rủi ro, bộ nhớ doanh nghiệp, model registry.
13. System Admin: tenant, users, policies, system health, system announcements.

## 5. Mobile app

Mobile không nên là bản thu nhỏ của web. Nên làm theo "task-first":

- Marketing: hôm nay cần làm gì, tìm KOC nhanh, xem chiến dịch, cập nhật giá/hợp đồng/nội dung, nhập kết quả.
- Quản lý Marketing: inbox duyệt, xem hồ sơ snapshot, approve/reject, giao rủi ro, duyệt ngân sách/thanh toán.
- Quản trị doanh nghiệp: duyệt cấp cao, xem ngân sách/ngưỡng, quản lý nhân viên cơ bản.
- Admin hệ thống: theo dõi sức khỏe hệ thống, khóa/mở tenant/user, xem job AI/model.

UI mobile nên dùng:

- Bottom navigation cho 3-4 nhóm chính.
- Card snapshot cho hồ sơ duyệt.
- Stepper cho vòng đời chiến dịch.
- Sheet/modal cho quyết định duyệt kèm lý do.
- Offline nhẹ cho draft form, nhưng quyết định duyệt phải online.

## 6. Lộ trình MVP

### Giai đoạn 1 - FE theo prototype

- Lập danh sách màn hình và thao tác từ HTML/SRS để chia việc và kiểm tra độ đầy đủ.
- Dựng layout, menu theo 4 vai trò và các thành phần dùng chung giống prototype.
- Triển khai các màn hình web với dữ liệu giả, bắt đầu từ luồng tạo chiến dịch, chọn KOC, gửi duyệt và nhận quyết định; tiếp tục phủ đủ các chức năng hiện có.
- Tách template, CSS, JavaScript và lớp truy cập dữ liệu theo module.
- Làm FE mobile với dữ liệu giả, ưu tiên các luồng xem chiến dịch, việc cần làm và phê duyệt.
- Đối chiếu giao diện và tương tác với prototype; chốt dữ liệu đầu vào/đầu ra cho API.

### Giai đoạn 2 - Nền móng BE và Supabase

- Đối chiếu schema với dữ liệu FE đã chốt rồi chạy schema Supabase.
- FastAPI kết nối Supabase, xác thực JWT, RBAC.
- Nối đăng nhập web/mobile với xác thực thật.
- CRUD company, profile, brand, KOC, campaign; thay dữ liệu giả bằng API theo từng module.

### Giai đoạn 3 - BE luồng Marketing

- Tạo chiến dịch, shortlist, scenario.
- Đàm phán, hợp đồng, nội dung, lịch đăng.
- Nhập kết quả campaign/KOC.

### Giai đoạn 4 - BE duyệt và quản trị

- Approval packet snapshot.
- Duyệt cấp 1, cấp cao, duyệt từng KOC.
- SLA, ủy quyền, điều kiện kèm theo, xin ngân sách.
- Audit log và notification inbox.

### Giai đoạn 5 - AI thực dụng

- Baseline scoring KOC bằng rule + feature.
- Model dự báo hiệu quả bằng scikit-learn/LightGBM.
- Lưu prediction, confidence, model version, explanation.
- Sai lệch predicted/actual để cải thiện model.

### Giai đoạn 6 - Hoàn thiện

- Báo cáo tuần CSV/PDF.
- Mobile UX polish.
- Test nghiệp vụ theo SRS.
- Seed dữ liệu demo để thuyết trình.

## 7. Cấu trúc thư mục clean

```text
pbl6/
  apps/
    backend/
      app/
        api/
        core/
        modules/
        services/
        workers/
        main.py
      tests/
    web/
      templates/
      static/
      components/
      tests/
    mobile/
      koc_ai_mobile/
        screens/
        services/
        state/
        widgets/
      tests/
  packages/
    ai_core/
      data_ingestion/
      features/
      models/
      training/
      evaluation/
      explainability/
    shared/
      schemas/
      constants/
  database/
    supabase/
      001_init_schema.sql
      002_seed_demo.sql
      003_auth_onboarding.sql
      004_member_invitations.sql
      005_seed_business_demo.sql
  data/
    raw/
    interim/
    processed/
    features/
    models/
    reports/
  docs/
```

## 8. Quy tắc chia việc cho team

- Một bạn phụ trách `database + backend core`.
- Một bạn phụ trách `web UI`.
- Một bạn phụ trách `mobile`.
- Một bạn phụ trách `AI + data`.
- Mỗi chức năng phải có: bảng DB, API, màn hình, test case nghiệm thu.

Ưu tiên code theo vòng đời chiến dịch, không theo từng role riêng lẻ. Ví dụ: làm "approval packet" thì làm đủ database, API, web/mobile cho Marketing gửi và Manager duyệt.

