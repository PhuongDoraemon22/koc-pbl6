# Huấn luyện và phục vụ AI tiếng Việt

Kết quả mới nhất: [báo cáo Markdown](AI_EXPERIMENT_REPORT.md), [bản Word](reports/ai/BAO_CAO_AI_KOC_AI.docx), [phụ lục số liệu 25/12](AI_RESULTS_ADDENDUM_20261225.md), [trạng thái](AI_DELIVERY_STATUS.md). Metadata đã tổng hợp 13 thí nghiệm, giữ V4 active; 31 checksum artifact đã kiểm khớp. Model 19 ngành và cảm xúc đã fine-tune ViSoBERT trên Colab T4. E5 giữ cố định; trích embedding GPU không phải fine-tune E5.

## Luồng trên web

1. Admin → **Kho dữ liệu KOC**: nhập JSON có nguồn hoặc **Lấy từ link miễn phí**. URL chuẩn `https://www.tiktok.com/@handle/video/ID` hoặc `/photo/ID`, không tham số. Xem trước rồi xác nhận; không dùng ngày đăng thay ngày đo.
2. **Dữ liệu AI**: tạo snapshot, đọc/sửa nhãn, loại mẫu không phù hợp và duyệt. Dữ liệu thô hoặc nhãn tự điền chưa được train.
3. Snapshot đã duyệt → **Tải gói Colab GPU**. Mở notebook, chọn **T4 GPU**, upload ZIP đầu vào khi được hỏi và chạy trong một giờ. Hết hạn thì tải gói mới từ Admin.
4. Notebook kiểm hash/chữ ký/split, đủ lớp ở ba tập và tối thiểu năm mẫu train/lớp; dừng khi không có CUDA. Không nhập tài khoản Supabase, JWT hoặc private key vào Colab. Chữ ký xác nhận preflight tại máy chủ, không phải truy vấn Supabase live từ Colab.
5. Notebook tự tải riêng model ZIP để tránh trình duyệt chặn nhiều file; report JSON vẫn sinh trong runtime và notebook in metric/hash. Nếu cần file report/baseline thì tải riêng từ Files pane. So baseline trên cùng split, chọn bằng validation. Test dùng nhiều lần phải gọi là benchmark phát triển.
6. **Model & Colab → Nhập checkpoint GPU · phân loại ngành**: chọn ZIP và nhập SHA-256. Máy chủ stream tối đa 450 MB, kiểm nguồn còn duyệt, hash/kiến trúc và toàn bộ dự đoán test CPU/GPU trước đăng ký.
7. Xem validation/test, nguồn/giới hạn, xác nhận pilot rồi kích hoạt. Nhập mới chưa tự kích hoạt. Một phiên bản active mỗi tác vụ; nguồn thu hồi không được phục vụ.

Luồng JSON/đầu phân loại nhỏ tối đa 18 MB và gói **baseline CPU** dùng cho đối chứng. Checkpoint cảm xúc GPU hiện cài bằng CLI; UIT-VSFC chưa thay đánh giá bình luận KOC có gold độc lập.

## CLI cho máy chủ / thí nghiệm

```powershell
.venv/Scripts/python.exe -m pip install -r apps/backend/requirements-ai.txt
.venv/Scripts/python.exe -m pip install -r apps/backend/requirements-transformer.txt
.venv/Scripts/python.exe -m packages.ai_core.suite prepare-encoder
.venv/Scripts/python.exe -m apps.backend.scripts.attest_ai_dataset <approved.jsonl> --output <input-folder>
.venv/Scripts/python.exe -m apps.backend.scripts.build_category_gpu_colab --folder <input-folder>
.venv/Scripts/python.exe -m apps.backend.scripts.build_category_comparison --folder <input-folder>
# Colab T4: chạy notebook, tải báo cáo/checkpoint và ghi hash thật.
.venv/Scripts/python.exe -m apps.backend.scripts.install_transformer <model.zip> --sha256 <hash-from-Colab>
.venv/Scripts/python.exe -m apps.backend.scripts.verify_transformer_serving <model.zip> <approved.jsonl> --sha256 <hash> --output <verification.json>
.venv/Scripts/python.exe -m apps.backend.scripts.deploy_ai_models <registry.zip> --activate --allow-pilot
```

Chuẩn bị encoder là thao tác chủ động; web không tải weights hoặc chạy remote code. Giữ TLS verification, hỗ trợ Hub 0.x/1.x theo backend HTTP tương ứng. CLI đăng nhập Admin tại máy chủ; private key nằm ngoài gói upload. Kích hoạt luôn kiểm nguồn hiện tại độc lập.

```powershell
.venv/Scripts/python.exe -m apps.backend.scripts.export_latest_ai_evidence
.venv/Scripts/python.exe -m apps.backend.scripts.build_ai_report
.venv/Scripts/python.exe -m apps.backend.scripts.build_srs_checklist
```

Git lưu mã/notebook nguồn/metadata/báo cáo. Corpus, JSONL đã duyệt, checkpoint lớn và credentials/private key được giữ ngoài Git trên máy làm việc. Máy triển khai khác cần artifact phù hợp hoặc chạy lại train. Không dùng fixture/demo làm outcome để báo đã train forecast/ranker.

## Cập nhật 25/12/2026

ViSoBERT v4 đang phục vụ: 495 caption/329 tài khoản/19 ngành,435/32/28; T4 fine-tune toàn bộ, chọn epoch7; val Macro-F1 82,81%, test benchmark phát triển Acc85,71%, Macro80,35%. CPU khớp 28/28; nguồn live kiểm trước kích hoạt.

V5 đã train trên T4 với 505/339,445/32/28: val77,89%, testAcc78,57%, Macro74,04%, thấp hơn v4 nên không active. V6 gồm 526/357,466/32/28: val87,37%, testAcc78,57%, Macro72,28%; validation cao nhưng test giảm. Hai report và hash đầu ra Colab đã lưu; Chrome chặn tải ZIP nhiều tệp nên bundle chưa được kiểm, cài hoặc activate. Web tiếp tục phục vụ v4. Holdout 32/28 đã dùng lặp nhiều lần, vì vậy cần test mới theo KOC/thời gian trước khẳng định tổng quát.

Snapshot mới có 22 caption tiếng Việt được rà; loại một mẫu train đã quá 365 ngày, giữ nguyên holdout. Chi tiết số phiên, SHA, confusion matrix, hyperparameter và nguồn nằm trong [báo cáo](AI_EXPERIMENT_REPORT.md) và [metadata](reports/ai/experiments_19_industries.json). Tham chiếu học thuật có số [1–11] và BibTeX tại [AI_REFERENCES.bib](AI_REFERENCES.bib). Không cộng dữ liệu mới vào số liệu của model cũ.

Audit ngày 25/12 phát hiện 39 video tiếng Việt mới sau khi loại trùng, nhóm gợi ý ngành xung đột và ID V6; đang chờ duyệt nhãn, chưa đưa vào snapshot hoặc train. Năm ngành không có ứng viên mới trong lô này. Xem [phân bố và nguồn](AI_DATA_ENRICHMENT_AUDIT_20261225.md). KOL.gov.vn có CSV công khai cho số liệu kênh, nhưng ảnh chụp xuất bản 2025 không có caption và không được tính vào dữ liệu classifier.

AI viết caption/kịch bản dùng Qwen3-4B-Instruct-2507 pretrained GGUF Q4_K_M, llama.cpp b13708 CPU. Đây không phải model dự án đã fine-tune bằng GPU. Cài Windows bằng `python -m apps.backend.scripts.prepare_content_writer`, sau đó khởi động lại web. Xem [hướng dẫn tính năng](AI_WEB_PRODUCT_GUIDE.md).

Migration026/027 và hàng đợi thủ công/tự động đã có. Autoqueue kiểm bằng database RAM; live chưa có forecast đủ điều kiện/chuỗi tuần để đánh giá drift vận hành. Tóm tắt hồ sơ/kết quả dùng template có kiểm soát; khác với LLM viết nội dung.
