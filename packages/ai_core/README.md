# AI Core

Đã bổ sung [suite tiếng Việt và inference trên web](../../docs/AI_IMPLEMENTATION.md): so TF-IDF với đầu phân loại trên E5, cảm xúc ba lớp, tìm theo nghĩa, tối ưu đội hình, đối chiếu nội dung và truy hồi chiến dịch. [Notebook mới](../../docs/notebooks/koc_ai_vietnam_colab.ipynb) xuất ZIP trọng số JSON để nhập vào **Model & Colab**; registry/inference cần migration 021. Pipeline ER có kiểm tra thời gian nhưng chưa có nhãn thực đủ để train trong đợt này. Xem [trạng thái thực nghiệm](../../docs/AI_DELIVERY_STATUS.md).

Đã train ngành/cảm xúc trên Google Colab thật và kích hoạt hai phiên bản `google_colab` ở Supabase ngày 15/12/2026. Báo cáo và notebook có output nằm trong tài liệu trạng thái; cả hai model vẫn ở mức `pilot`.

```powershell
.\.venv\Scripts\python.exe -m packages.ai_core.colab --vietnam-suite
.\.venv\Scripts\python.exe -m packages.ai_core.suite prepare-encoder
.\.venv\Scripts\python.exe -m packages.ai_core.suite prepare-sentiment
.\.venv\Scripts\python.exe -m packages.ai_core.suite train-sentiment data/processed/sentiment-vsfc.json
```

`portable.py` chỉ dựng các estimator cố định từ JSON đã kiểm tra. `runtime.py` nạp model local theo phiên bản active từ SQL; không tải model trong request. `planning.py` chứa tối ưu/rule/template, `forecasting.py` chứa dự báo ER đúng kỳ đo. Các phần mô tả bên dưới về joblib/CLI là pipeline baseline cũ vẫn được giữ để đối chiếu, không phải định dạng nạp model trên web.

Package này chứa toàn bộ logic AI, tách khỏi UI và API.

Đã có [workspace chuẩn bị dataset](../../docs/AI_DATASETS.md) qua migration `019`/`020` và [pipeline huấn luyện phân loại ngành caption](../../docs/AI_TRAINING.md): đọc JSONL, xác minh snapshot còn được duyệt bằng JWT Admin, train TF-IDF + Logistic Regression, chọn cấu hình trên validation và đánh giá test. Chỉ dùng snapshot được duyệt còn hiệu lực, không đọc nguồn thô hoặc bỏ cờ loại trừ hàng loạt.

```powershell
.\.venv\Scripts\python.exe -m pip install -r packages/ai_core/requirements.txt
.\.venv\Scripts\python.exe -m packages.ai_core smoke-test
.\.venv\Scripts\python.exe -m packages.ai_core inspect data/processed/caption-v1.jsonl
.\.venv\Scripts\python.exe -m packages.ai_core train data/processed/caption-v1.jsonl --email admin@example.com
```

Model và báo cáo có phiên bản nằm ở `data/models/content_category` và `data/reports/content_category`. Trạng thái thử nghiệm, chưa tự ghi registry Supabase, kích hoạt hoặc phục vụ dự đoán trên web. `smoke-test` dùng dữ liệu tổng hợp riêng trong `test-results/`, không gọi Supabase.

Chạy `python -m packages.ai_core.colab` để tạo notebook và gói mã upload lên Google Colab ở `test-results/colab/`. Xem [hướng dẫn Colab và vai trò của model với các chỉ số KOC](../../docs/AI_TRAINING.md).

```text
ai_core/
  datasets.py        hợp đồng JSONL, kiểm tra mẫu và chia tập
  remote.py          xác minh snapshot qua RPC bằng JWT Admin
  training.py        train/select/evaluate/save artifact và báo cáo
  smoke.py           dữ liệu tổng hợp để kiểm thử pipeline
  __main__.py        CLI inspect/train/smoke-test
  tests/             kiểm thử dữ liệu, xác minh và huấn luyện
```

Luồng hiện tại:

1. Nhận JSONL đã duyệt hoặc tải snapshot bằng UUID qua RPC người dùng.
2. Kiểm tra hợp đồng, rò rỉ KOC/caption và đối chiếu với bản đã duyệt còn hiệu lực.
3. Fit TF-IDF và classifier chỉ trên train.
4. Chọn cấu hình bằng validation, đánh giá test và so với baseline ngành phổ biến nhất.
5. Kiểm tra lại hiệu lực rồi lưu model/metadata vào `data/models`, báo cáo vào `data/reports`.

Suite mới đã có ghi `ai_model_versions`, `ai_training_runs`, chuyển active version và inference theo JWT, ghi `ai_assistance_events` bằng migration 021. Artifact JSON có model version, nguồn và báo cáo. CLI baseline cũ ở trên không tự làm các bước này. `ai_predictions`/`prediction_deviations` chưa được nối thành theo dõi sai số tương lai; không công bố confidence đã hiệu chỉnh.

## Phân biệt dữ liệu thật và demo

`database/supabase/005_seed_business_demo.sql` chỉ phục vụ kiểm thử nghiệp vụ. Không dùng các bản ghi này để train, đánh giá model, tính thống kê ngành hoặc suy diễn hiệu quả thương mại của KOC. Seed không ghi hồ sơ KOC, kết quả đo lường hay các bảng AI. Quan hệ/hợp đồng/giá minh họa gắn với KOC thật vẫn là dữ liệu demo, không biến thành sự thật về KOC đó.

Pipeline dữ liệu chiến dịch sau này phải kiểm tra cả nguồn gốc dữ liệu và tenant cha; không chỉ kiểm tra `koc_profiles`. Ví dụ lọc campaign trước khi join bảng con:

```sql
select c.*
from public.campaigns c
join public.companies tenant on tenant.id = c.company_id
where tenant.metadata ->> 'is_demo' is distinct from 'true'
  and c.metadata ->> 'is_demo' is distinct from 'true'
  and c.metadata ->> 'exclude_from_ai_training' is distinct from 'true';
```

Đây chỉ là quy tắc loại demo, không chứng minh các hàng còn lại đã có số liệu thật hoặc được phép sử dụng. Pipeline caption hiện chỉ nhận snapshot được RPC duyệt, không truy vấn campaign hoặc nguồn thô. Quy tắc dữ liệu chiến dịch này chưa được triển khai thành pipeline.

## Nguồn KOC Nhập Qua Admin

[Luồng JSON Apify](../../docs/KOC_DATA_IMPORT.md) ở `app/modules/studio/koc_imports.py` là nghiệp vụ nhập nguồn, chưa phải pipeline train. Từ migration `015`, hồ sơ nhập mang `metadata.exclude_from_ai_training=true`; các bảng bài/snapshot cũng có cột loại trừ. Dataset được phép phải được xây dựng riêng sau kiểm tra quyền sử dụng và chất lượng, không tự bỏ cờ hoặc coi mọi hàng không phải demo là được train.

Giữ ranh giới: nguồn quan sát công khai, kết quả riêng của doanh nghiệp, fixture kiểm thử và dataset đã được phép dùng là các loại khác nhau. Không hồi dựng followers tại ngày đăng từ followers hiện tại; mẫu 20 bài không chứng minh toàn bộ lịch sử 90 ngày hoặc 12 tháng Cons. Chưa chạy train/model hoặc ghi dự đoán khi nhập dữ liệu.

