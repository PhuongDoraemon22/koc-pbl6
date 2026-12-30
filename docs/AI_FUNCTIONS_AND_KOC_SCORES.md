# AI trong KOC.AI: chức năng, model và chỉ số đánh giá KOC

Tài liệu này đối chiếu mã đang có với [kế hoạch dự án](PROJECT_PLAN.md), [công thức KOC](KOC_METRICS.md), [pipeline train](AI_TRAINING.md) và [hướng dẫn tích hợp](AI_IMPLEMENTATION.md). Phân biệt mã đã triển khai với model đã train/kích hoạt; trạng thái môi trường thật và kết quả thực nghiệm ở [AI_DELIVERY_STATUS.md](AI_DELIVERY_STATUS.md). PhoBERT/LightGBM/LLM ghi là đề xuất chưa được triển khai.

## 1. Đồ án dùng AI để làm gì?

Mục tiêu sản phẩm là hỗ trợ doanh nghiệp chọn KOC phù hợp với một chiến dịch, hiểu lý do lựa chọn, lập phương án trong ngân sách, kiểm tra nội dung và đối chiếu kỳ vọng với kết quả thực. Đăng nhập, phân quyền, duyệt, CRM, hợp đồng, thanh toán, lịch và nhập số liệu là nghiệp vụ phần mềm, không tự trở thành AI khi được tự động hóa.

| Vị trí trong đồ án | Công việc AI dự kiến | Mục đích | Tình trạng thực tế |
| --- | --- | --- | --- |
| Admin → Dữ liệu AI | Snapshot/gán nhãn/duyệt/xuất/thu hồi; train/evaluate và quản lý model | Dataset/model truy vết được | Có notebook Colab, import ZIP JSON, registry, xem đánh giá và kích hoạt/tắt qua web; cần migration 021. |
| Hồ sơ KOC → Phân tích AI | Phân loại ngành/chủ đề caption | Hiểu nội dung KOC và Cons trên mẫu | Có TF-IDF và đầu Logistic Regression trên E5, chọn theo validation; API tổng hợp nhãn trên mẫu quan sát. Không tự sửa nhãn nguồn. |
| Khám phá KOC | Tìm theo nghĩa từ brief | Tìm người có nội dung liên quan, có bằng chứng | Có E5 multilingual local, xếp theo top-3 bài gần brief và trả link nguồn. Không gọi cosine là Fit. |
| Hồ sơ/Shortlist | Tổng hợp thành phần và giải thích | Chọn KOC có lý do | ER/AF theo nguồn; PP/CES thử nghiệm trên mẫu khi đủ đầu vào. PF cần model ER active/cohort; Fit giữ null khi thiếu yếu tố. |
| Nội dung/Bình luận/Rủi ro | Cảm xúc, ngành, trùng caption và cờ cần xem | Hỗ trợ người kiểm tra | Đã train baseline cảm xúc tiếng Việt; API tổng hợp mẫu bình luận. Rule thương hiệu đã có; chưa train model vi phạm/rủi ro riêng. |
| Chiến dịch → Kịch bản | Đề xuất đội hình theo brief/ngân sách | Lập phương án khả thi | Tối ưu 0/1 theo điểm tương đồng và phí có nguồn. Pipeline Ridge dự báo ER bảy ngày đã có; chưa đủ nhãn thời gian để train model thật. |
| Nội dung → Brief/Tuân thủ | Gợi ý khung và đối chiếu quy tắc | Giúp soạn/rà soát, người duyệt quyết định | Có template từ chiến dịch, phân loại/cảm xúc và rule từ tránh/ý bắt buộc/nhãn quảng cáo. Không phải LLM hoặc kết luận pháp lý. |
| Kết quả → Bộ nhớ doanh nghiệp | Truy hồi chiến dịch/brief/số liệu | Tìm lại thông tin có nguồn | Có truy hồi bằng E5 trong tenant, trả trích đoạn/link/số liệu. Chưa dùng LLM để sinh tóm tắt hoặc tự suy diễn bài học. |

Admin → Kho dữ liệu KOC, Apify và worker thu thập là luồng lấy/chuẩn hóa dữ liệu. Việc quét được tài khoản không có nghĩa đã train model hoặc có điểm AI.

## 2. Dùng model nào, train cái gì?

| Bài toán | Model/cách làm | Đầu vào → mục tiêu học | Dữ liệu cần | Dùng kết quả ở đâu? |
| --- | --- | --- | --- | --- |
| Phân loại ngành caption — **đã triển khai** | TF-IDF ký tự 3–5 + Logistic Regression; so với đầu Logistic Regression trên encoder E5 cố định | Caption → một nhãn ngành | Snapshot được duyệt, chia theo KOC; chọn model/C bằng validation | Phân bố ngành và Cons thử nghiệm trên mẫu caption. |
| Phân loại ngành tốt hơn — **ứng viên so sánh** | Fine-tune `vinai/phobert-base` với đầu phân loại | Caption → ngành | Cùng tác vụ nhưng cần đa dạng KOC/chủ đề và bộ đánh giá đủ lớp | So Macro-F1 với baseline; chỉ thay khi có bằng chứng tốt hơn. |
| Cảm xúc tiếng Việt — **đã có baseline** | TF-IDF ký tự + Logistic Regression ba lớp | Văn bản → tích cực/trung tính/tiêu cực | UIT-VSFC có nhãn tác giả; cần thêm tập đánh giá bình luận KOC để kiểm tra chuyển miền | Scmt và Sent thử nghiệm từ mẫu bình luận; chưa đo cảm xúc dành riêng cho thương hiệu. |
| Tìm theo nghĩa — **đã triển khai** | `intfloat/multilingual-e5-small`, FastEmbed ONNX, cosine | Brief/nội dung → vector 384 chiều | Encoder pretrain, chưa fine-tune retrieval trong dự án | Tìm KOC, bài làm bằng chứng, Sim mẫu và truy hồi chiến dịch. |
| Dự báo ER — **pipeline đã có, chưa train thật** | Baseline lịch sử so với Ridge trên log ER, chọn bằng MAE validation | Feature có trước thời điểm dự báo → ER sau bảy ngày | Ít nhất 90 cặp bản đo thật/ba KOC; chia thời gian, loại vùng chồng kỳ đo | Dự báo → PF trong cohort khi model active đủ điều kiện. Không dự báo doanh thu/đơn hàng từ ER. |
| Xếp hạng nội dung — **đã triển khai** | Top-3 cosine theo KOC; `LGBMRanker` chỉ là hướng mở rộng | Brief + bài có nguồn → thứ tự liên quan | Chưa có nhãn phù hợp chiến dịch độc lập để train ranker | Gợi ý khám phá; độ tương đồng được phân biệt với Fit. |
| Tối ưu đội hình — **đã triển khai** | Dynamic programming 0/1 với ngân sách, số lượng, tỷ trọng phí, ngành bắt buộc | Các ứng viên và phí → đội hình khả thi | Phí được ghi nhận; không điền phí thiếu bằng 0 | Gợi ý để người dùng đối chiếu/lưu qua nghiệp vụ; thuật toán tối ưu không có bước train. |
| Tuân thủ/rủi ro nội dung — **mở rộng** | Rule có bằng chứng; model phân loại nhiều nhãn khi có dataset | Nội dung + bộ quy tắc → cờ cần kiểm tra | Nhãn vi phạm được duyệt riêng và phiên bản quy tắc | Màn Tuân thủ/Rủi ro; không tự thay người duyệt. |
| Bộ nhớ doanh nghiệp/tóm tắt — **mở rộng** | Truy hồi bằng embedding + mô hình sinh văn bản huấn luyện sẵn | Câu hỏi + tài liệu chiến dịch được phép xem → câu trả lời có trích nguồn | Tài liệu/số liệu theo đúng doanh nghiệp và quyền người dùng | Bộ nhớ, báo cáo, hỗ trợ brief. Chưa chọn/tích hợp model sinh văn bản, không train bằng bộ caption hiện tại. |

PhoBERT, LightGBM, ranker học máy và LLM sinh văn bản vẫn là hướng mở rộng, không phải model đã train. Nguồn đang dùng: [E5](https://huggingface.co/intfloat/multilingual-e5-small), [FastEmbed](https://github.com/qdrant/fastembed), [UIT-VSFC](https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback). Các hướng khác: [PhoBERT](https://github.com/VinAIResearch/PhoBERT), [LightGBM](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.LGBMRegressor.html).

PhoBERT là encoder tiếng Việt đã pretrain; fine-tune là học thêm cho đúng nhãn của bài toán. Bản `vinai/phobert-base` cần bước tách từ phù hợp; không đưa caption thô vào rồi coi như đã xử lý đúng. Encoder MiniLM có giới hạn độ dài, nên cách chia/tổng hợp nội dung dài cũng cần được đánh giá.

### Dataset 528 caption hiện tại đủ cho bài toán nào?

Dataset v2 hiện có 528 caption, 11 KOC và ba ngành: Mỹ phẩm, Quần áo nam, Thời trang nữ. Nó cung cấp nhãn ngành; không có nhãn cảm xúc, nhãn phù hợp brief hoặc mục tiêu ER để train các model đó.

Train/validation/test có 425/29/74 mẫu. Validation hiện chỉ có Mỹ phẩm; test thiếu Quần áo nam. Baseline TF-IDF trước đây đạt Accuracy khoảng 45,9%, Macro-F1 khoảng 30,6%. Đầu phân loại E5 được chọn bằng validation đạt Accuracy 79,73%, Macro-F1 51,08% trên cùng test. Đây vẫn là test chưa đại diện đủ ba ngành; không kết luận model đã tốt cho toàn bộ KOC Việt Nam. Cần bổ sung KOC mỗi ngành và tạo snapshot chia tập mới; không sửa bản đã duyệt.

Không dùng xác suất nhãn ngành làm điểm Fit, Sim hoặc cảm xúc. Không coi Accuracy/F1 của bộ phân loại là điểm đánh giá một KOC.

## 3. Các chỉ số đánh giá KOC và cách tính

Các công thức dưới đây là quy ước hiện tại của dự án, thực thi ở `apps/backend/app/modules/metrics.py`; không phải chuẩn chung bắt buộc của mọi nền tảng. Hệ số/trọng số hiện là giá trị khởi tạo, chưa được học hoặc hiệu chỉnh bằng kết quả chiến dịch.

### 3.1. ER — tỷ lệ tương tác

Đo mức tương tác quan sát được so với lượt xem:

```text
ER_bài = (likes + comments + shares + saves) / views
ER_KOC (%) = 100 × median(ER_bài hợp lệ)
```

Hiện chọn tối đa 20 bài mới nhất trong 90 ngày và bản quan sát mới nhất hợp lệ của mỗi bài. Không cộng nhiều snapshot của cùng bài. Views phải lớn hơn 0; thiếu số liệu không điền 0. Ví dụ 500 likes + 30 comments + 20 shares + 10 saves, 10.000 views thì ER bài = 5,6%.

ER này tính theo views. Trường `engagement_rate` cũ ở thẻ khám phá có thể là số nhập từ nguồn; phải phân biệt với ER trung vị mới trong panel chỉ số.

### 3.2. AF — khả năng khuếch đại/lan truyền tương đối

Kết hợp tương tác có trọng số với độ phủ tương đối so với followers:

```text
A_bài = (3 × shares + 2 × comments + likes) / views
X_bài = min(10, views / followers)
AF_raw = median(A_bài) × [1 + ln(1 + median(X_bài))]
AF = PR(AF_raw)
```

Shares được trọng số 3, comments trọng số 2. `ln` là log tự nhiên. Followers ưu tiên số đo tại bài; thiếu mới dùng số hiện tại và không hồi dựng thành lịch sử. Followers đo được bằng 0 là đầu vào không hợp lệ cho tỷ lệ, không được tự thay.

`PR` là phân vị trong nhóm tham chiếu cùng ngành, nền tảng, bậc followers:

```text
PR(x) = 100 × [số giá trị nhỏ hơn x + 0,5 × số giá trị bằng x] / N
```

Các bậc followers hiện là dưới 10K, 10K–dưới 100K, 100K–dưới 500K, từ 500K. Cần tối thiểu hai hồ sơ có giá trị; mức tối thiểu này chỉ đủ để tính toán, chưa chứng minh nhóm so sánh đại diện.

AF_raw không phải phần trăm hoặc điểm 0–100; AF sau PR mới là điểm chuẩn hóa tương đối. Không cần model huấn luyện riêng để tính công thức AF.

### 3.3. PP — Passion Point, mức phù hợp/nhất quán nội dung

```text
PP = 100 × (0,50 × Sim + 0,30 × Cons + 0,20 × Sent)
```

| Thành phần | Ý nghĩa cần đo | Tình trạng cách tạo đầu vào |
| --- | --- | --- |
| Sim | Tương đồng nội dung theo brief | Panel AI dùng trung bình top-3 cosine E5, chặn về 0–1; không phải xác suất đã hiệu chỉnh. |
| Cons | Nhất quán ngành trên mẫu | Tỷ lệ caption được model gợi ý đúng ngành mục tiêu trên số caption phân tích. Chưa chứng minh bao phủ đủ 12 tháng. |
| Sent | Cảm xúc trên bình luận thu thập | `(positive−negative+1)/2`; bình luận trung tính nằm trong mẫu số. Chưa đo riêng thái độ với thương hiệu. |

Cons đã được tổng hợp trong API phân tích trên mẫu quan sát. Không dùng vài chục caption để kết luận đã có đầy đủ lịch sử 12 tháng. API trả `ai_scope=observed_content_sample`, model version và giới hạn nguồn.

PP chỉ có số khi Sim, Cons và Sent đều có đầu vào; model ngành riêng lẻ không tạo đủ PP.

### 3.4. CES — Content Creation Score, điểm chất lượng/hoạt động nội dung

```text
CES = 100 × [0,35 × Q + 0,25 × Scmt + 0,20 × (1 − DR) + 0,20 × Act]
Q = PR(ER_KOC) / 100
Scmt = (positive − negative + 1) / 2
Act = min(1, số bài trong 90 ngày / 12)
```

- **Q:** vị trí tương đối của ER trong cohort, đổi về 0–1.
- **positive, negative:** tỷ lệ bình luận tích cực/tiêu cực trong tập bình luận đủ điều kiện. Bình luận trung tính nằm trong mẫu số; tổng hai tỷ lệ không vượt 1.
- **Scmt:** cảm xúc bình luận chuẩn hóa về 0–1. Ví dụ tích cực 50%, tiêu cực 10% thì Scmt = 0,7.
- **DR:** panel AI dùng `1−số caption khác nhau sau chuẩn hóa/số caption quan sát`. Đây là trùng văn bản chính xác trên mẫu, chưa phải phát hiện video/hình ảnh giống nhau hoặc đạo nội dung giữa KOC.
- **Act:** mức hoạt động quan sát trong cửa sổ 90 ngày, bão hòa ở 12 bài. Đếm lịch sử đủ điều kiện, không chỉ số bài dùng lấy trung vị ER.

Model cảm xúc cung cấp Scmt trên mẫu; Q và Act lấy từ số liệu có nguồn. Mẫu bình luận không đại diện mặc nhiên cho toàn bộ khán giả. Thiếu yếu tố thì CES giữ null.

### 3.5. PF — điểm hiệu quả dự báo theo brief

```text
ER_dự_đoán = model_dự_báo(feature_KOC, brief, điều kiện chiến dịch)
PF = PR(ER_dự_đoán)
```

PF chỉ dùng dự báo từ model ER đang active, cùng horizon bảy ngày, trong cohort cùng ngành/nền tảng/bậc follower của API chỉ số. Model hiện được thiết kế theo lịch sử KOC, chưa học ảnh hưởng riêng của brief/thương hiệu. ER lịch sử chỉ hiển thị làm tham chiếu và không được đổi tên thành PF.

Pipeline Ridge có kiểm tra feature/outcome theo thời gian, loại demo và so baseline lịch sử. Hiện chưa đủ nhãn outcome để train model thật; PF giữ null. Đơn hàng/doanh thu/ROAS là các mục tiêu khác, chỉ làm khi có dữ liệu tương ứng.

### 3.6. Fit — mức phù hợp tổng hợp theo mục tiêu chiến dịch

```text
Fit = w_AF × AF + w_PP × PP + w_CES × CES + w_PF × PF
```

| Mục tiêu | AF | PP | CES | PF |
| --- | ---: | ---: | ---: | ---: |
| Cân bằng | 30% | 25% | 25% | 20% |
| Nhận biết | 40% | 15% | 20% | 25% |
| Cân nhắc | 15% | 30% | 35% | 20% |
| Chuyển đổi | 15% | 20% | 20% | 45% |
| Duy trì | 10% | 40% | 25% | 25% |

Fit phụ thuộc chiến dịch; cùng KOC có thể có Fit khác khi brief/mục tiêu khác. Phép tổng hợp không cần train một model riêng. Hiện code trả `null` nếu thiếu bất cứ yếu tố nào; không điền 0 hoặc tự chia lại trọng số để tạo điểm.

Ngân sách được xem riêng: `fee_share = phí tham khảo KOC / ngân sách chiến dịch`. Trên 25% là tín hiệu cảnh báo; trên 40% bị loại khỏi gợi ý mặc định khi request có campaign với ngân sách dương và có mức phí tham khảo. Gợi ý trả danh sách cùng tên/mức phí/tỷ trọng của hồ sơ bị loại để người dùng biết lý do. Phí chưa biết không bị suy đoán và vẫn được giữ ở trạng thái cần hỏi giá. Quy tắc chỉ lọc gợi ý mặc định, không chặn thao tác shortlist thủ công; nó không thay đổi công thức Fit.

### 3.7. Contrib — đóng góp vào chênh lệch điểm

```text
Contrib_yếu_tố = trọng_số × (điểm_KOC − điểm_trung_bình_nhóm)
```

Ví dụ PP = 73, trung bình PP nhóm = 65, trọng số PP = 0,25 thì đóng góp là +2 điểm so với nhóm. Đây là giải thích số học của công thức trọng số, chưa phải SHAP hoặc giải thích cho một model học máy phức tạp.

### Ví dụ ghép công thức

Ví dụ minh họa với đầu vào giả định, không phải điểm hồ sơ thật: AF = 62,5; Sim = 0,8; Cons = 0,7; Sent = 0,6; Q = 0,6; Scmt = 0,7; DR = 0,1; Act = 0,8; PF = 80.

```text
PP = 100 × (0,50×0,8 + 0,30×0,7 + 0,20×0,6) = 73
CES = 100 × (0,35×0,6 + 0,25×0,7 + 0,20×0,9 + 0,20×0,8) = 72,5
Fit_cân_bằng = 0,30×62,5 + 0,25×73 + 0,25×72,5 + 0,20×80 = 71,125
```

## 4. Chỉ số kết quả kinh doanh dùng để đánh giá hợp tác

Đây là số liệu đo lường, không phải output của bộ phân loại ngành. Theo `business_metrics()` hiện tại:

| Chỉ số | Ý nghĩa | Công thức hiện tại |
| --- | --- | --- |
| CTR | Tỷ lệ nhấp | clicks / views; nhân 100 khi hiển thị % |
| CVR | Tỷ lệ chuyển đổi từ nhấp sang đơn | orders / clicks; nhân 100 khi hiển thị % |
| CPV | Chi phí cho mỗi lượt xem | cost / views |
| CPE | Chi phí cho mỗi tương tác | cost / (likes + comments + shares + saves) |
| ROAS | Doanh thu quy được trên chi phí | attributed_revenue / cost; hiển thị theo lần |
| ROI theo quy ước code | Phần vượt chi phí theo doanh thu quy được | ROAS − 1; nhân 100 khi hiển thị % |

ROI hiện là quy ước đơn giản của code, chưa thể hiện giá vốn/toàn bộ lợi nhuận thực. Không có doanh thu quy được hoặc số đơn thì giữ thiếu, không suy ra từ followers/lượt xem. Các khoản tiền phải cùng đơn vị; mẫu số 0/không biết không tạo tỷ lệ.

Đánh giá nội dung/đúng hạn/giao tiếp trong màn Đánh giá KOC là nhận xét nghiệp vụ của người dùng. Hiện không phải nhãn AI tự sinh; có thể chuẩn bị thành dữ liệu học sau khi kiểm tra mục tiêu và chất lượng nhãn.

## 5. Đánh giá model khác với chấm điểm KOC

| Model/bài toán | Chỉ số đánh giá model đề xuất |
| --- | --- |
| Ngành/cảm xúc | Macro-F1, precision/recall/F1 từng lớp, confusion matrix, số KOC/mẫu mỗi lớp; Accuracy chỉ là một góc nhìn |
| Tương đồng/tìm kiếm | Recall@K/NDCG@K hoặc đánh giá cặp phù hợp bằng nhãn người; kiểm tra bộ truy vấn có ngành khác nhau |
| Dự báo ER | MAE, RMSE, R² khi bộ test phù hợp; so với baseline ER lịch sử trên dữ liệu theo thời gian |
| Ranking KOC | NDCG@K/Recall@K theo từng chiến dịch và nhãn phù hợp có nguồn |
| Tối ưu đội hình | Ràng buộc có được thỏa không, ngân sách, giá trị mục tiêu; kết quả dự báo vẫn cần kiểm chứng riêng |
| Tuân thủ/rủi ro | Precision/recall từng nhãn và số cảnh báo sai/bỏ sót; người duyệt xác nhận |
| Bộ nhớ/tóm tắt | Truy hồi đúng tài liệu, trích nguồn đúng, câu trả lời được dữ kiện hỗ trợ, không lẫn doanh nghiệp |

Không dùng điểm tự sinh, fixture/demo hoặc kết quả tương lai làm nhãn để đánh giá chính model đang tạo chúng. Xác suất Logistic Regression chưa hiệu chỉnh; chưa coi là độ tin cậy đã được kiểm chứng.

## 6. Vận hành với dữ liệu hiện có

1. Áp dụng migration 021, cài encoder và backend theo [AI_IMPLEMENTATION.md](AI_IMPLEMENTATION.md).
2. Chạy [notebook tiếng Việt](notebooks/koc_ai_vietnam_colab.ipynb), nhập gói JSON và kích hoạt model sau khi xem đánh giá. Train local để kiểm chứng được ghi riêng với train Colab thật.
3. Dùng gợi ý có nguồn ở Khám phá/Hồ sơ/Kịch bản/Nội dung/Kết quả. Giữ quyền quyết định ở người dùng, không tự ghi đè hồ sơ hay quyết định duyệt.
4. Bổ sung KOC theo ngành, bình luận có nhãn độc lập và bộ truy vấn brief để đánh giá đúng miền; tạo snapshot mới khi thay split/nhãn.
5. Thu thập feature/outcome ER đúng kỳ để train dự báo. Khi chưa đủ, giao diện hiển thị thiếu dữ liệu, không tạo PF/Fit giả.

Google Colab là môi trường chạy; baseline ngành chạy CPU, còn fine-tune encoder có thể dùng GPU. Chuyển môi trường không tự bổ sung nhãn hoặc cải thiện độ đại diện của dataset. Notebook/gói mã và hướng dẫn ở [AI_TRAINING.md](AI_TRAINING.md).
