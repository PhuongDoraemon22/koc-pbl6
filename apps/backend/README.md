# Backend

AI tiếng Việt được phục vụ tại `/api/v1/ai`, dùng JWT/CSRF và SQL registry của migration 021. Cài `requirements-ai.txt`, chuẩn bị encoder và nạp model theo [AI_IMPLEMENTATION.md](../../docs/AI_IMPLEMENTATION.md); [AI_TRAINING.md](../../docs/AI_TRAINING.md) có notebook và hợp đồng dữ liệu dự báo. Không nạp joblib/pickle do browser upload.

Backend hiện dùng FastAPI và Supabase SDK. Giao diện tại `apps/web` được phục vụ bằng Jinja2 trên cùng server. Xem [hướng dẫn Auth](../../docs/AUTH_SETUP.md).

```text
app/
  main.py
  core/        config, auth, RBAC, logging
  api/         route versioning: /api/v1
  modules/     auth, companies, kocs, campaigns, approvals, budgets, reports
  services/    Supabase client, file storage, AI client
  workers/     background jobs: reports, training triggers
tests/
```

Backend chịu trách nhiệm:

- Verify Supabase JWT.
- Map user sang `profiles.role`.
- Kiểm tra quyền theo role trước khi thao tác.
- Ghi `audit_logs` cho quyết định quan trọng.
- Tạo approval snapshot bất biến.

Các bổ sung nghiệp vụ không AI và migration `014`: [nhập/xuất bảng tính, lịch, ngân sách nhóm và checklist](../../docs/BUSINESS_COMPLETION.md). Bộ đọc bảng tính và DTO số liệu nằm trong `app/modules/studio/spreadsheets.py` và `measurements.py`, không nằm trong package train AI.

Nhập hồ sơ KOC từ JSON Apify: `app/modules/studio/koc_imports.py`, router `app/api/koc_imports.py`, migration `015`. Admin kiểm tra/xác nhận qua JWT và RPC, không gọi scraper hoặc train. Xem [hợp đồng dữ liệu và hướng dẫn vận hành](../../docs/KOC_DATA_IMPORT.md).

Quét trực tiếp một username: `app/modules/studio/koc_scans.py` điều phối job, `app/services/apify.py` gọi provider có timeout/giới hạn, router `app/api/koc_scans.py`, migration `016`. Không retry POST có thể tính phí, không tự train. Xem [cấu hình Apify và nghiệm thu](../../docs/KOC_SCANS.md).

Tìm ứng viên theo từ khóa: DTO/parser ở `app/modules/studio/koc_discovery.py`, `KocDiscoveryService` dùng chung lifecycle trong `koc_scans.py`, router `app/api/koc_discovery.py`, migration `017`. Candidate staging riêng, chuyển sang quét có tổng chi phí và ID ổn định; xem [hướng dẫn](../../docs/KOC_DISCOVERY.md).

Worker nhắc trong ứng dụng: `python -m apps.backend.scripts.send_reminders` chỉ xem trước; thêm `--send` để gửi thật. Cần cấu hình lịch chạy bên ngoài, không có job tự ghi database khi khởi động API.

