# KOC.AI PBL6

Phần **AI tiếng Việt** đã có mã huấn luyện Colab, model JSON/registry, tìm KOC theo brief, phân tích caption/cảm xúc, tối ưu ngân sách, đối chiếu nội dung và truy hồi chiến dịch. Cần migration `021_ai_runtime.sql`, encoder local và model được nhập/kích hoạt. Xem [cách tích hợp](docs/AI_IMPLEMENTATION.md), [huấn luyện Colab](docs/AI_TRAINING.md) và [trạng thái thực nghiệm/việc còn phụ thuộc dữ liệu](docs/AI_DELIVERY_STATUS.md). Các mô tả “AI để sau/chưa bật” trong các mốc nghiệp vụ cũ bên dưới là lịch sử trước suite này.

Ngày **15/12/2026** đã chạy notebook thật trên Google Colab, kích hoạt hai model ngành/cảm xúc trong Supabase và kiểm tra API/giao diện thật. Model ở mức thử nghiệm; dự báo ER chưa train do thiếu bản đo tương lai đúng kỳ. Kết quả, phiên bản và notebook đã chạy được ghi trong tài liệu trạng thái ở trên.

[Vòng đời Marketing](docs/MARKETING_LIFECYCLE.md) đã nối gợi ý AI → shortlist/kịch bản/nội dung → phê duyệt → ghi nhận bài đăng → số đo/đánh giá → quyết toán → đóng và tra cứu. Có bảng tám chặng, lịch tuần, mẫu lời mời và mười nhóm báo cáo CSV/Excel. Kiểm thử toàn luồng dùng database tạm, không ghi số đo hoặc giao dịch giả vào Supabase thật.

Đã triển khai đăng ký, đăng nhập và trang chủ với FastAPI + Jinja2 + Supabase. Xem [hướng dẫn chạy và cấu hình Auth](docs/AUTH_SETUP.md).

Module **Nhân sự → Mời thành viên** đã có FE/BE và migration `004`. Xem [hướng dẫn sử dụng và cấu hình email](docs/MEMBERS_SETUP.md).

Phần web **nghiệp vụ thủ công cho 4 vai trò** đã bổ sung qua `007` → `008`: nội dung, hợp tác, thanh toán, kết quả và quản trị. AI để sau. Xem [bảng đối chiếu, cách cài và giới hạn](docs/WEB_PARITY.md) trước khi nghiệm thu; không cần chạy lại seed và không tạo KOC/AI giả.

Vai Marketing dùng [không gian Studio](docs/MARKETING_STUDIO.md) với điều hướng ngang và bộ nhận diện gốc. Nhóm [nghiệp vụ chiến dịch](docs/CAMPAIGN_WORKFLOWS.md) cần migration `006`, có tạo/sửa, công việc, chi phí, KPI, kịch bản, hồ sơ/ngân sách/điều kiện và duyệt nhiều cấp.

[Kịch bản chiến dịch chỉnh trực tiếp](docs/SCENARIO_WORKBENCH.md) cần `011_scenario_workbench.sql` sau `010`: ba phương án, chi phí thủ công có nguồn, shortlist, so sánh/thử thay đổi và chọn gửi duyệt. Dự báo/tối ưu AI chưa bật.

[KOC theo HTML gốc](docs/KOC_PARITY.md) cần `012_koc_workspace.sql` sau `011`: khám phá/hồ sơ/so sánh, thao tác nhiều KOC, shortlist ba nhóm và CRM có lịch sử. Dùng dữ liệu nguồn thật, không seed KOC hoặc sinh điểm AI.

[Bộ tính chỉ số KOC theo SRS v0.1](docs/KOC_METRICS.md) cần `013_koc_metrics.sql` sau `012`: nguồn bài đăng, ER trung vị, AF và cấu trúc PP/CES/PF/Fit mới. Giữ nguyên quyền/luồng duyệt cũ; phần cần AI chưa sinh điểm.

[Bổ sung web không AI](docs/BUSINESS_COMPLETION.md) cần `014_business_completion.sql` sau `013`: nhập CSV/XLSX có xem trước, báo cáo Excel, chỉ số kinh doanh có nguồn, lịch/thao tác nhiều nội dung, hạn mức nhóm, đối thủ, rủi ro, nhật ký và worker nhắc việc. Có checklist bốn vai trò và các tích hợp còn thiếu; không tự chạy SQL hoặc gửi thông báo lên Supabase thật.

[Nhập hồ sơ KOC từ JSON Apify](docs/KOC_DATA_IMPORT.md) cần `015_koc_data_import.sql` sau `014`: Admin xem trước/xác nhận lô, lưu nguồn và snapshot, chống trùng, hiển thị hồ sơ/bài đăng ở Marketing. Không tự thu thập, gọi dịch vụ trả phí hoặc train AI. Đây là bước chuẩn bị dữ liệu thật, hiện ưu tiên trước Android.

[Quét TikTok trực tiếp từ @username/link hồ sơ](docs/KOC_SCANS.md) cần `016_koc_scans.sql` sau `015`: Admin bật Apify ở backend, xác nhận chi phí, theo dõi run và xem ER/AF thô trước khi lưu. Mặc định tắt, có giới hạn bài/chi phí và không tự retry run trả phí. PP/CES/PF/Fit thiếu nguồn hoặc mô hình vẫn chưa có điểm.

[Tìm ứng viên theo từ khóa trước khi quét](docs/KOC_DISCOVERY.md) cần `017_koc_discovery.sql` sau `016`: tìm tác giả từ video, gộp trùng ID, lưu danh sách chọn/bỏ qua riêng, xác nhận tổng chi phí trước khi quét tối đa 2 người mỗi đợt. Không tự đưa ứng viên vào kho KOC hoặc train AI.

[Thu thập sâu KOC](docs/KOC_COLLECTIONS.md) cần `018_koc_collections.sql` sau `017`: worker tự chạy cùng backend, lấy lịch sử 365 ngày và mẫu bình luận trong tổng trần hai lượt đã xác nhận; mặc định 50 bài/30 bình luận, có trạng thái worker và danh sách tự cập nhật. Xem trước dữ liệu thiếu và Admin duyệt nhập; giữ ER/AF trong 90 ngày, không tự train hoặc sinh PP/CES/PF/Fit.

[Chuẩn bị dataset AI](docs/AI_DATASETS.md) cần `019_ai_dataset_workspace.sql` rồi `020_ai_dataset_profile_labels.sql` sau `018`: Admin kiểm tra nguồn, tạo bản chụp caption có phiên bản và nhãn tự điền từ hồ sơ, kiểm tra/sửa/loại mẫu, duyệt điều kiện sử dụng và xuất JSONL. Chia tập theo KOC, giữ nguyên nguồn gốc, có thu hồi và nhật ký; chưa chạy train hoặc sinh điểm AI.

[Huấn luyện phân loại ngành caption](docs/AI_TRAINING.md): CLI đọc JSONL, xác minh snapshot được duyệt còn hiệu lực, train TF-IDF + Logistic Regression, chọn cấu hình qua validation và báo cáo test. Lưu model/báo cáo local có phiên bản; có `smoke-test` riêng dùng dữ liệu tổng hợp. Chưa kích hoạt model trên web hoặc sinh điểm PP/CES/PF/Fit.

[Chức năng AI, model và chỉ số KOC](docs/AI_FUNCTIONS_AND_KOC_SCORES.md): vị trí AI trong đồ án, phân biệt phần đã làm/đề xuất, dữ liệu để train từng bài toán và định nghĩa/cách tính ER, AF, PP, CES, PF, Fit cùng các chỉ số kinh doanh.

[Mobile Python/Kivy](apps/mobile/README.md) đã tích hợp nhánh `appmobile` tại commit `b717100`: giao diện clay, tạo/sửa chiến dịch, công việc/nội dung/kết quả, kho KOC/shortlist, giá/hợp đồng, hồ sơ duyệt, ngân sách và thanh toán theo quyền. App dùng chung backend/API hiện tại, không cần migration mới. Kiểm thử native trên Windows; chưa build APK hoặc chạy trên Android/iOS thật.

Để thử nhanh đủ bốn vai trò bằng tài khoản Supabase thật, xem [tài khoản demo](docs/DEMO_ACCOUNTS.md). Mật khẩu chỉ nằm trong `.local/demo_accounts.json`, không đưa vào source code.

Bộ dữ liệu mẫu nghiệp vụ: chạy `database/supabase/005_seed_business_demo.sql` sau khi đã có tài khoản demo. Có thương hiệu, chiến dịch, nội dung, duyệt, ngân sách, cảnh báo và nhân sự; không tạo KOC/AI giả. Xem [hướng dẫn seed](docs/BUSINESS_DEMO_DATA.md).

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Repo này đang có 2 tài sản gốc:

- `KOC.AI Studio — theo vai trò (v16).html`: prototype UI/UX để hình dung nghiệp vụ.
- `KOC.AI — Đặc tả yêu cầu phần mềm (SRS).docx`: đặc tả yêu cầu.

Các thư mục mới trong repo là bộ khung triển khai thật, không thay thế prototype HTML.

Ngôn ngữ giao diện mặc định là **tiếng Việt** cho cả web và mobile. Nhãn, trạng thái, thông báo và lỗi hiển thị cho người dùng phải bằng tiếng Việt; tên bảng, trường dữ liệu và mã trong source code vẫn dùng tiếng Anh để team dễ bảo trì.

## Hướng triển khai đề xuất

- Backend: Python + FastAPI, kết nối Supabase PostgreSQL/Auth/Storage.
- Web: giao diện giống prototype HTML, tách Jinja2 template, CSS và JavaScript; gọi chung API backend.
- Mobile: Python + Kivy/KivyMD, ưu tiên các luồng thao tác nhanh trên điện thoại.
- AI: Python package riêng để train, đánh giá, lưu model và sinh dự đoán.
- Database: chạy file `database/supabase/001_init_schema.sql` trong Supabase SQL Editor.

Hướng ban đầu: FE web theo prototype và FE mobile với dữ liệu giả, chốt hợp đồng API, sau đó làm BE và kết nối Supabase. Ưu tiên hiện tại: nghiệm thu web, nhập nguồn KOC thật và triển khai AI; build Android làm sau.

## Cấu trúc chính

```text
apps/
  backend/       FastAPI API, RBAC, nghiệp vụ, kết nối Supabase
  web/           Web UI tách khỏi prototype, dùng API backend
  mobile/        App mobile Python/Kivy, API client và kiểm thử riêng
packages/
  ai_core/       Pipeline train AI, feature engineering, explainability
  shared/        DTO/schema/hằng số dùng chung
database/
  supabase/      SQL schema, seed demo, tài liệu kết nối Supabase
data/
  raw/           Dữ liệu thô để train
  interim/       Dữ liệu trung gian đã chuẩn hóa
  processed/     Dataset sạch
  features/      Feature store đơn giản
  models/        Model artifact local
  reports/       Báo cáo đánh giá model
docs/
  PROJECT_PLAN.md
```

## Bắt đầu với Supabase

1. Tạo project Supabase mới.
2. Mở SQL Editor và chạy `database/supabase/001_init_schema.sql`.
3. Chạy `database/supabase/003_auth_onboarding.sql`, sau đó `database/supabase/004_member_invitations.sql` để dùng Auth, đăng ký doanh nghiệp và mời nhân sự. Dữ liệu mẫu nghiệp vụ dùng file `005` sau khi có tài khoản demo; tránh file `002` vì có KOC/AI giả.
4. Copy `.env.example` thành `.env` rồi điền URL/key từ Supabase.

