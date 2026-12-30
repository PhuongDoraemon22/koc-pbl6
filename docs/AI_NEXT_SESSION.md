# Bàn giao AI/web — 26/12/2026

## Trạng thái đã xác minh

- Web chạy tại `http://127.0.0.1:8000/app`; session Uvicorn foreground hiện là 95087. Supabase health HTTP 200.
- Regression hiện tại: **792 passed, 0 failed**, một cảnh báo deprecation Starlette/httpx.
- QA Supabase thật đã chạy lại cho Marketing, Quản lý Marketing, Quản trị doanh nghiệp và Admin; không lỗi JavaScript ở 1440/390 px.
- Marketing product QA: map/brief/10 gợi ý/shortlist/2 phương án; caption và video script được tạo bằng model local, sửa, lưu nháp; content-check HTTP 200. Chỉ campaign `[QA AI]` bị thay đổi, không đăng nội dung hay ghi số KOC giả.
- Sửa `packages/ai_core/transformer_runtime.py`: model chỉ dùng text nên bỏ tích hợp torchvision tùy chọn khỏi đường nạp XLM-R. Cả ViSoBERT ngành 19 lớp và sentiment 3 lớp suy luận CPU thành công; content-check không còn làm process crash.
- Ô số theo chuẩn Việt Nam và quick presets đã qua UI QA.
- Migration viral 032 đã chạy trong Supabase. CatBoost pilot run `20261226T061859Z-vitied24h` active/local-ready. Report: [viral momentum pilot](reports/ai/viral_momentum_pilot_20261226.md).
- Checklist hiện **11/12 luồng người dùng hoàn tất**; mục 6–7 có đầu ra tham chiếu lịch sử và trạng thái coverage rõ ràng, không đồng nghĩa đã nghiệm thu độ chính xác forecast. Mục 11 chờ đủ Actual campaign đúng kỳ để chứng minh học/cải thiện.

## Dữ liệu và model

- ViSoBERT ngành v4 `20261220T135717Z-2a8360ff` vẫn active: 495 caption / 329 tài khoản / 19 ngành; split 435/32/28; T4 validation Macro-F1 82,81%, test Acc 85,71%, Macro-F1 80,35%. V5/v6 chưa phát hành; V6 test Macro-F1 72,28%, thấp hơn v4 trên bộ test phát triển dùng lại.
- ViTIED viral pilot dùng 3.762 cặp train/validation và 293 cặp streaming test; threshold top-quintile, target log-view-growth giữa hai snapshot 18–30 giờ. Streaming Precision 0,8475, Recall 0,4274, MAE 0,1369 log views, R² −0,0759. Không coi là final-view, doanh thu, ROAS hay xác suất viral.
- Production coverage thấp: 1/12 hồ sơ đầu có 20 bài đủ input; 5/5 KOC QA shortlist thiếu input. UI giải thích và không sinh score.
- KOL.gov.vn CSV tải kiểm schema: 2.333 dòng; nhiều followers/views/likes trống hoặc 0, không có ngày đo theo dòng. Không nhập Supabase/Git. Audit tạm chỉ trong `.local`.
- 366 hồ sơ có follower và ER tham chiếu từ nguồn/lịch sử, nhưng chỉ 26/366 có 10 bài hợp lệ trong 90 ngày; phí đã xác nhận 0/366. Xem [coverage report](reports/ai/koc_data_coverage_20261226.md).

## Git và artifact

Branch đang mở: `feat/ai-v16-completion-20261225`, tracking branch cùng tên trên `origin`. Commit `4c2cb2e` đã push thành công sau khi dùng Windows Schannel xác minh TLS. Secret-pattern scan sạch, `git diff --cached --check` sạch. `apps/mobile/README.md` và file Word 43 MB `Bao_cao_updated_v2.docx` còn ở workspace nhưng không được đưa vào commit này.

Model bundle và local checkpoints nằm ngoài Git; máy clone khác cần nhập lại bundle, không chỉ pull branch. Không commit raw ViTIED, demo credentials hoặc bất kỳ `.env`.

## Sleep và server

Sleep-inhibit helper đã được chạy lại 26/12, status ghi `System sleep is inhibited while this helper runs.` PID nằm trong `.local/ai-awake-20261226.pid`. Uvicorn đang chạy; không tắt máy nếu tiếp tục demo.

## Tài liệu chính

- [Checklist AI 12 chức năng](AI_FUNCTION_CHECKLIST.md)
- [Trạng thái bàn giao](AI_DELIVERY_STATUS.md)
- [Báo cáo thí nghiệm](AI_EXPERIMENT_REPORT.md)
- [Phụ lục Word viral momentum](reports/ai/PHU_LUC_VIRAL_MOMENTUM_20261226.docx)
- [Quyết định dataset](AI_DATASET_DECISIONS.md)
- [Hướng dẫn demo](AI_WEB_PRODUCT_GUIDE.md)
- [Đối chiếu prototype v16](AI_V16_COVERAGE.md)
