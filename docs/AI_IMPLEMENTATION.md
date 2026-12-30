# AI tiếng Việt: tích hợp và triển khai

Phần AI có mã huấn luyện, suy luận local, registry và giao diện sử dụng. Ngày 15/12/2026 đã train thật trên Google Colab và kích hoạt hai model ngành/cảm xúc trên Supabase của dự án. Các model ở mức thử nghiệm; trạng thái triển khai, chỉ số và giới hạn nằm ở [AI_DELIVERY_STATUS.md](AI_DELIVERY_STATUS.md).

## Luồng hệ thống

```mermaid
flowchart LR
  A[Apify: bài và bình luận công khai] --> B[Kho nguồn có timestamp]
  B --> C[Snapshot ngành được Admin kiểm tra và duyệt]
  C --> D[Google Colab: kiểm tra nguồn, train, validation, test]
  E[Dataset cảm xúc tiếng Việt có nhãn riêng] --> D
  F[Feature và outcome ER đúng kỳ đo] --> D
  D --> G[ZIP trọng số JSON và báo cáo]
  G --> H[Admin nhập và kích hoạt phiên bản]
  H --> I[API AI theo JWT người dùng]
  J[Encoder E5 local] --> I
  I --> K[Tìm KOC, hồ sơ, kịch bản, nội dung, kết quả]
```

## Các chức năng trên ứng dụng

Các bước tiếp nhận kết quả AI đã nối vào [vòng đời Marketing](MARKETING_LIFECYCLE.md): xác nhận thêm một KOC/đội hình vào shortlist, đưa giả định vào kịch bản đang sửa và tạo bản nháp nội dung từ khung brief. Tất cả bước lưu tiếp tục qua lệnh nghiệp vụ, kiểm tra phiên bản và quyền hiện có; không tự chốt phí hoặc duyệt nội dung.

| Vị trí | Hành vi | Cách làm và giới hạn |
| --- | --- | --- |
| Admin → Dữ liệu AI → Model & Colab | Tải mã/notebook, nhập ZIP, xem đánh giá, kích hoạt/tắt model | Không nạp pickle/joblib từ browser; kiểm tra đường dẫn, kích thước, trọng số hữu hạn và SHA-256. Mỗi tác vụ có một phiên bản active. |
| Marketing → Khám phá KOC | Nhập brief tiếng Việt, nhận KOC cùng các bài gần brief nhất | E5 multilingual, cosine; xếp theo trung bình ba nội dung gần nhất. Điểm tương đồng không được gọi là Fit/xác suất thành công. |
| Hồ sơ KOC → Tổng quan → Phân tích AI | Phân bố ngành, cảm xúc bình luận, thành phần PP/CES và các chỉ số đủ nguồn | Tối đa 50 caption trong cửa sổ 365 ngày, 100 bình luận trong 90 ngày. Mỗi bài/bình luận dùng quan sát mới nhất. Phạm vi là mẫu đã thu thập, chưa chứng minh bao phủ trọn 12 tháng. |
| Chiến dịch → Kịch bản | Lập đội hình gợi ý trong ngân sách và số lượng | Tối ưu 0/1 bằng dynamic programming, có giới hạn tỷ trọng phí và ngành bắt buộc qua API. Chi phí được làm tròn theo hướng không vượt ngân sách. Hồ sơ thiếu phí không được giả định là miễn phí. |
| Nội dung | Phân loại ngành/cảm xúc bản nháp, đối chiếu brief, ý bắt buộc, từ tránh, nhãn quảng cáo | Rule theo cấu hình thương hiệu và model thử nghiệm; chỉ gợi ý cho người duyệt. Không tự đổi trạng thái nội dung. |
| Nội dung → Gợi ý khung brief | Tạo khung tiếng Việt từ thông tin chiến dịch được phép xem | Template có nguồn, chưa dùng LLM để sinh văn bản; không thêm công dụng hay kết quả thương mại không có trong dữ liệu. |
| Kết quả → Tra cứu chiến dịch | Tìm brief/số liệu chiến dịch gần câu hỏi, mở nguồn | Truy hồi bằng embedding, SQL giới hạn tenant trước khi đưa dữ liệu vào encoder. Trả trích đoạn và nguồn; chưa phải chatbot sinh câu trả lời. |
| Kết quả → Tham chiếu ER | Hiển thị ER lịch sử hoặc dự báo bảy ngày từ model đủ điều kiện | Pipeline dự báo đã có; khi thiếu nhãn tương lai, không train và không tự điền PF/Fit. |

PP ở panel AI dùng `Sim=mean(top-3 cosine)` chặn 0–1, `Cons=tỷ lệ caption được model gợi ý đúng ngành mục tiêu`, `Sent=(tỷ lệ tích cực−tỷ lệ tiêu cực+1)/2`. CES dùng Q/Act từ số liệu có nguồn, Scmt từ mẫu bình luận và DR từ tỷ lệ caption trùng sau chuẩn hóa. Không đánh đồng cảm xúc chung với thái độ riêng dành cho thương hiệu. Đây là chỉ số **thử nghiệm trên mẫu quan sát**, không phải xác nhận lịch sử đầy đủ.

## Cài máy chủ

Backend kết nối bằng `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` và `SUPABASE_SECRET_KEY` trong `.env`. **Không cần `DATABASE_URL` để chạy ứng dụng, thu thập dữ liệu, huấn luyện qua snapshot API hoặc nhập/kích hoạt model.** `DATABASE_URL` chỉ là tùy chọn cho script áp dụng SQL trực tiếp.

Từ gốc repo:

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps/backend/requirements-ai.txt
.\.venv\Scripts\python.exe -m packages.ai_core.suite prepare-encoder
```

Kiểm tra registry AI qua chính kết nối Supabase hiện có (mật khẩu Admin nhập ẩn):

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.setup_ai --email admin@example.com
```

Nếu Supabase chưa tìm thấy hàm AI (`PGRST202`), chạy [021_ai_runtime.sql](../database/supabase/021_ai_runtime.sql) sau 020 trong **Supabase Dashboard → SQL Editor**. Giữ nguyên URL và khóa API trong `.env`. Nếu muốn script tự áp dụng SQL thay cho SQL Editor, có thể cấu hình `DATABASE_URL` thật rồi chạy:

```powershell
.\.venv\Scripts\python.exe -m pip install "psycopg[binary]>=3.2,<4"
.\.venv\Scripts\python.exe -m apps.backend.scripts.setup_ai --apply
```

Script kiểm tra Supabase API trước và không chặn registry đã sẵn sàng chỉ vì `DATABASE_URL` còn trống/mẫu. Migration không sửa dataset đã duyệt, không tự bỏ cờ loại trừ training của nguồn thô, không gọi Apify và không tự kích hoạt model.

Có thể nhập model bằng CLI sau khi migration sẵn sàng:

```powershell
.\.venv\Scripts\python.exe -m apps.backend.scripts.deploy_ai_models data/models/koc-ai-category.zip data/models/koc-ai-sentiment.zip --email admin@example.com --activate --allow-pilot
```

Mật khẩu được nhập ẩn; không truyền qua tham số dòng lệnh. `--allow-pilot` xác nhận dùng model thử nghiệm đã xem giới hạn; không nâng chất lượng model thành production.

Biến môi trường:

```dotenv
MODEL_REGISTRY_DIR=./data/models
AI_ENCODER_DIR=./data/models/embedding
AI_EMBEDDING_ENABLED=true
```

Khởi động lại backend, train theo [AI_TRAINING.md](AI_TRAINING.md), nhập và kích hoạt model ở web. Giữ thư mục `data/models/deployed` và cache embedding khi triển khai lại. Nếu có nhiều máy chủ, mỗi máy cần cùng artifact/cache; SQL active version là nguồn quyết định, máy thiếu file không được tự dùng model khác.

Đầu phân loại E5 ghi fingerprint của trọng số/tokenizer. Máy chủ phải có cùng fingerprint trước khi suy luận; cache được chốt vào đúng snapshot local, không tự chuyển phiên bản encoder trong request. Phí từ campaign/tenant demo bị loại khỏi đầu vào tối ưu; bộ nhớ hiển thị nhãn dữ liệu minh họa và chỉ trả bản đo có kỳ hợp lệ.

## Hợp đồng API

Tất cả endpoint dưới `/api/v1/ai`. POST yêu cầu session và CSRF như các API nghiệp vụ khác; không nhận `company_id`/`actor_id` từ client.

| Endpoint | Quyền/chức năng |
| --- | --- |
| `GET /status` | Trạng thái model active/encoder |
| `GET /models`, `GET /colab` | Admin xem registry/tải notebook và mã |
| `POST /models/import` | Admin upload trường multipart `file`, tối đa 18 MB |
| `POST /models/{id}/activate` | Admin chuyển phiên bản hoặc tắt; `active`, `allow_pilot` |
| `POST /recommend` | Doanh nghiệp: `brief`, `campaign_id` tùy chọn, `category`, `limit` |
| `POST /kocs/{id}/analyze` | Phân tích một KOC theo cùng ngữ cảnh |
| `POST /optimize` | Thêm `budget_million`, `min_count`, `max_count`, `max_fee_share`, `required_categories` |
| `POST /content/check` | `text`, `campaign_id` tùy chọn, `required_terms` |
| `POST /content/brief` | `campaign_id`; tạo khung có nguồn |
| `POST /memory` | `question`; chỉ truy hồi dữ liệu trong tenant |
| `POST /forecast` | `campaign_id`; đối chiếu tối đa 30 KOC trong shortlist |

`ai_runtime_models` kiểm tra lại trạng thái snapshot trước mỗi request dùng model. Thu hồi dataset làm model liên quan biến mất khỏi tập active phục vụ inference, dù file local còn tồn tại. Admin có thể tắt/kích hoạt phiên bản khác. Các thao tác được ghi audit/`ai_assistance_events`; log giữ ID, phiên bản, số lượng và nguồn, không sao chép toàn bộ brief/bình luận vào log.

## Kiểm thử và giới hạn đánh giá

```powershell
.\.venv\Scripts\python.exe -m pytest packages/ai_core/tests apps/backend/tests/test_ai_runtime.py -q
node apps/backend/tests/ai_runtime_postgres.mjs
.\.venv\Scripts\python.exe -m apps.backend.scripts.ai_runtime_qa
```

Test dùng PostgreSQL RAM, tài khoản giả và model fixture riêng. Báo cáo browser không phải số liệu đánh giá model thật. Unit test notebook mô phỏng upload/Secrets/download; ngoài ra, đợt bàn giao đã chạy notebook thật trên Google Colab bằng phiên Google người dùng, tải về đủ model/báo cáo/notebook có output và kiểm tra API thật sau triển khai. Xem bằng chứng trong tài liệu trạng thái.

Cần thêm bộ đánh giá theo brief có nhãn độc lập để đo Recall@K/NDCG; thêm bình luận KOC có nhãn thật để đánh giá chuyển miền cảm xúc; thêm bản đo tương lai để train ER. Quy tắc nội dung chưa phải model phát hiện vi phạm pháp luật. Không gọi template brief/truy hồi trích đoạn là LLM/RAG sinh văn bản.

Nguồn kỹ thuật: [E5 và quy tắc prefix](https://huggingface.co/intfloat/multilingual-e5-small), [FastEmbed](https://github.com/qdrant/fastembed), [dataset UIT-VSFC và nhãn/giới hạn giấy phép](https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback), [Colab FAQ](https://research.google.com/colaboratory/faq.html).
