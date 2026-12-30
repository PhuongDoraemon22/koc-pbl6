# Supabase

## Thứ tự chạy

1. Chạy `001_init_schema.sql` trong Supabase SQL Editor.
2. Chạy `003_auth_onboarding.sql`, sau đó `004_member_invitations.sql` để dùng Auth, đăng ký/xét duyệt doanh nghiệp và mời nhân sự.
3. Tạo bốn tài khoản demo qua [hướng dẫn tài khoản](../../docs/DEMO_ACCOUNTS.md), nếu chưa có.
4. Chạy `005_seed_business_demo.sql` để nạp dữ liệu nghiệp vụ mẫu vào doanh nghiệp demo, không tạo KOC/AI giả. Xem [danh sách và hướng dẫn seed](../../docs/BUSINESS_DEMO_DATA.md).
5. Chạy **`006_campaign_workflows.sql`** để bật ghi chú, công việc, chi phí, KPI, kịch bản, hồ sơ duyệt và ngân sách. Không cần chạy lại seed. Xem [nghiệp vụ chiến dịch](../../docs/CAMPAIGN_WORKFLOWS.md).
6. Chạy **`007_role_workspaces.sql` → `008_manual_business_workflows.sql`** để bật các nghiệp vụ thủ công và quản trị cho cả bốn vai trò. Nếu đã có `006`, chỉ cần hai file này. Không chạy lại `006` sau `008`. Xem [bảng đối chiếu web](../../docs/WEB_PARITY.md).
7. Chạy **`009_marketing_home.sql`** để bổ sung dashboard cá nhân Marketing theo HTML gốc: nhiệm vụ, XP, hộp việc, số liệu có nguồn, lịch và hoạt động. Nếu đã có `008`, chỉ cần file `009`. Xem [Không gian của tôi](../../docs/MARKETING_HOME.md).
8. Chạy **`010_campaign_parity.sql`** để cập nhật danh mục/readiness và thao tác định hướng chiến lược. Nếu đã chạy tới `009`, chỉ cần file `010`. Xem [đối chiếu Chiến dịch](../../docs/CAMPAIGN_PARITY.md).
9. Chạy **`011_scenario_workbench.sql`** để bật màn Kịch bản chỉnh trực tiếp: chi phí thủ công có nguồn, so sánh/thử thay đổi, tối đa ba phương án và kiểm tra ngân sách khi chọn/gửi duyệt. Xem [Kịch bản](../../docs/SCENARIO_WORKBENCH.md). Nếu đã có `010`, chỉ cần `011`; không chạy lại `006` hoặc `008` sau `011` vì sẽ ghi đè bộ điều phối RPC mới.
10. Chạy **`012_koc_workspace.sql`** để bổ sung bộ lọc/hồ sơ KOC, thao tác hàng loạt, shortlist và CRM/lịch sử liên hệ. Nếu đã có `011`, chỉ cần `012`. Không seed KOC/AI; xem [đối chiếu KOC và định dạng nguồn](../../docs/KOC_PARITY.md).
11. Chạy **`013_koc_metrics.sql`** để bổ sung dữ liệu nguồn và bộ tính chỉ số theo SRS v0.1. Giữ nguyên quyền/luồng duyệt hiện tại; không seed hoặc train AI. Xem [quy ước công thức và dữ liệu](../../docs/KOC_METRICS.md).
12. Chạy **`014_business_completion.sql`** để bổ sung nhập/xuất Excel, số liệu có attribution, lịch/bulk nội dung, ngân sách nhóm, đối thủ, rủi ro, audit và worker nhắc việc. Nếu đã có `013`, chỉ cần file `014`; không chạy lại các migration trước sau `014`. Xem [hướng dẫn và checklist](../../docs/BUSINESS_COMPLETION.md).
13. Chạy **`015_koc_data_import.sql`** để bật Admin → Kho dữ liệu KOC: nhập JSON Apify có xem trước/xác nhận, giữ snapshot/nguồn, chống trùng và đưa hồ sơ thật vào Marketing. Nếu đã có `014`, chỉ cần `015`; không seed hoặc tự train AI. Xem [cách lấy tệp và nhập KOC](../../docs/KOC_DATA_IMPORT.md).
14. Chạy **`016_koc_scans.sql`** để lưu job quét trực tiếp từ @username/link hồ sơ. Sau khi bật Apify ở backend, Admin có thể tạo run với giới hạn chi phí, xem tiến độ/chỉ số và xác nhận lô nhập. Migration không tự gọi dịch vụ hoặc train; xem [cấu hình và giới hạn](../../docs/KOC_SCANS.md).
15. Chạy **`017_koc_discovery.sql`** để bật tìm ứng viên theo từ khóa trước khi quét chi tiết: danh sách riêng, chọn/bỏ qua, nguồn video và tổng chi phí cho tối đa 2 tài khoản mỗi đợt. Dùng chung token Apify ở backend; xem [hướng dẫn](../../docs/KOC_DISCOVERY.md). Không seed KOC, gọi provider hoặc train khi chạy SQL.

Nếu không dùng dữ liệu minh hoạ, thứ tự là **001 → 003 → 004 → 006 → 007 → 008 → 009 → 010 → 011 → 012 → 013 → 014 → 015 → 016 → 017 → 018 → 019**. `005` là dữ liệu mẫu tùy chọn; không cần chạy lại schema. Xem [hướng dẫn Auth](../../docs/AUTH_SETUP.md) để cấu hình email và tài khoản Admin đầu tiên.

**Không dùng `002_seed_demo.sql` cho yêu cầu KOC/AI thật:** đây là seed prototype cũ, có hồ sơ KOC và model metrics giả. File `005` thay thế nhu cầu dữ liệu mẫu nghiệp vụ nhưng không tự xóa dữ liệu bạn đã nạp từ `002`.

## Thu Thập Sâu KOC

Sau `017`, chạy thêm **`018_koc_collections.sql`** để có hàng đợi, worker riêng, lịch sử 365 ngày, mẫu bình luận và duyệt nhập nguồn. Không chạy lại các migration hoặc seed trước đó. Migration không tự gọi Apify hoặc train AI. Xem [hướng dẫn cấu hình và chạy worker](../../docs/KOC_COLLECTIONS.md).

## Chuẩn bị dataset AI

Sau `018`, chạy **`019_ai_dataset_workspace.sql`** rồi **`020_ai_dataset_profile_labels.sql`** để bật Admin → Dữ liệu AI: kiểm tra nguồn, snapshot caption có phiên bản, tự điền nhãn từ ngành hồ sơ để người dùng kiểm tra/sửa/loại mẫu, duyệt quyền sử dụng, xuất và thu hồi JSONL. Nếu đã có `019`, chỉ chạy thêm `020`; nhãn và phiên bản cũ được giữ nguyên. Không đổi cờ loại trừ ở nguồn, không chạy train hoặc gọi provider. Xem [hướng dẫn dataset](../../docs/AI_DATASETS.md).

## Ghi chú kết nối

- Backend hiện dùng Supabase Python SDK/Data API. `DATABASE_URL` dành cho query/migration PostgreSQL trực tiếp khi cần.
- Key mới là `SUPABASE_PUBLISHABLE_KEY` và `SUPABASE_SECRET_KEY`; backend cũng hỗ trợ tên legacy `SUPABASE_ANON_KEY` và `SUPABASE_SERVICE_ROLE_KEY`.
- Secret/service-role key chỉ đặt ở backend, không đưa vào web/mobile.
- RLS bảo vệ multi-tenant. Các RPC nghiệp vụ và FastAPI kiểm tra lại role/trạng thái/chủ chiến dịch; `007`/`008` chặn ghi trực tiếp để không bỏ qua kiểm tra nghiệp vụ. Service-role key không được đưa cho người dùng.

