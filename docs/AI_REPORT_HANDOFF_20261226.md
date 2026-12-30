# Tài liệu nền viết các chương AI của KOC.AI

**Ngày chốt thông tin: 26/12/2026**
**Dùng cho:** bổ sung Chương 7 “Kết quả”, cập nhật các mục AI liên quan ở Chương 3–4 và viết phần kiểm thử/kết luận.
**Phạm vi:** ứng dụng web KOC.AI; ứng dụng mobile do thành viên khác phụ trách.

> Tài liệu này gom thông tin đã đối chiếu từ mã nguồn, tài liệu thí nghiệm và QA của dự án. Phân biệt rõ ba việc: chức năng đã nối vào luồng web; mô hình đã được huấn luyện/đánh giá; và đầu ra chỉ được bật khi dữ liệu đủ điều kiện. Không biến số liệu lịch sử thành dự báo, không gọi điểm tương đồng là xác suất thành công và không tự điền dữ liệu thiếu.

## 1. Bối cảnh đề tài và cách nối với báo cáo hiện có

Đề tài là **KOC.AI: Nền tảng quản lý hoạt động Marketing với KOC, có AI hỗ trợ**. Hệ thống phục vụ ba vai trò nghiệp vụ: Nhân viên Marketing, Quản lý Marketing và Quản trị doanh nghiệp; Admin hệ thống quản lý dữ liệu và phiên bản AI. AI hỗ trợ tìm kiếm, phân tích, soạn nội dung và ra quyết định; người dùng có thẩm quyền vẫn chịu trách nhiệm duyệt, chốt ngân sách, giá và xuất bản nội dung.

Bản `Bao_cao_KOC_AI_PBL6_Chuong1-4.docx` có khung Chương 7, nhưng các đoạn 7.1, 7.2, 7.4, 7.5 và Bảng 7.1–7.2 vẫn là nội dung dự kiến ở thời điểm trước khi huấn luyện. Cụ thể, bản hiện tại còn ghi thư mục dữ liệu trống, “chưa thực hiện huấn luyện”, và các metric chưa đo. Hãy thay những đoạn này bằng kết quả trong tài liệu, không giữ đồng thời hai trạng thái đối lập.

Các chỗ trong Chương 1–4 cũng mô tả trạng thái cũ: Bảng 3.2; phần mô hình nhúng/phân loại ở Chương 3; kết luận Chương 2; Bảng 4.8 và kết luận Chương 4. Khi sửa, hãy ghi đây là trạng thái triển khai cập nhật đến 26/12/2026. Không viết ngược rằng mô hình đã có ở các mốc trước khi thực sự được huấn luyện.

Khung Chương 7 hiện có thể giữ nguyên và điền như sau:

| Mục trong báo cáo | Nội dung nên đưa vào |
|---|---|
| 7.1 Tập dữ liệu | Snapshot 19 ngành, dữ liệu UIT-VSFC, tập riêng cho pilot ViTIED và kiểm kê dữ liệu KOC thật; nêu rõ từng tập có mục đích khác nhau. |
| 7.2 Tham số và độ đo | Tách metric phân loại, sentiment, xếp hạng tăng trưởng sớm và các chỉ số KOC lịch sử. |
| 7.3 Baseline | TF-IDF + Logistic Regression, multilingual-E5 đóng băng + đầu Logistic Regression; thêm xếp hạng theo ER/view cho pilot. |
| 7.4 Huấn luyện | Fine-tune ViSoBERT trên Colab Tesla T4; pipeline CatBoost GPU riêng; Qwen là model pretrained chạy local, không ghi là dự án đã fine-tune. |
| 7.5 Kết quả và so sánh | Dùng đúng bảng kết quả ở Mục 5; nêu kích thước tập test và giới hạn để người đọc hiểu độ bất định. |
| 7.6 Kết quả ứng dụng | Mô tả luồng theo vai trò, ảnh chụp từ web và phân biệt số liệu lịch sử với đầu ra dự báo. |

## 2. Tóm tắt kiến trúc AI trên web

Giao diện web tiếng Việt gọi backend FastAPI. Backend kiểm quyền, doanh nghiệp, nguồn dữ liệu và điều kiện đầu vào trước khi gọi các dịch vụ AI cục bộ hoặc thuật toán nghiệp vụ. Supabase PostgreSQL lưu hồ sơ KOC, bài đăng/quan sát, chiến dịch, kết quả, dataset snapshot, phiên bản model và dự đoán. Việc đăng ký phiên bản không đồng nghĩa tự động kích hoạt: model được kiểm hash, schema, suy luận CPU và nguồn trước khi phục vụ.

Các nhóm phương pháp hiện có:

1. **Mô hình tự fine-tune:** ViSoBERT cho phân loại 19 ngành và sentiment tiếng Việt; CatBoost GPU cho pilot xếp hạng đà tăng lượt xem rất sớm.
2. **Mô hình pretrained dùng suy luận:** multilingual-E5 để truy hồi ngữ nghĩa; Qwen3-4B-Instruct để tạo caption/kịch bản. Qwen chạy local qua llama.cpp và chưa fine-tune riêng cho dự án.
3. **Thuật toán nghiệp vụ:** lọc theo brief, tính chỉ số, tối ưu đội hình theo ngân sách, so sánh kịch bản, kiểm tra quy tắc thương hiệu và quyền phê duyệt.
4. **Tóm tắt có kiểm soát:** template tổng hợp dữ liệu người dùng được phép xem, có liên kết/giải thích nguồn; không tự suy ra dữ liệu còn thiếu.

Ở môi trường được QA, các chức năng AI dùng model local/self-hosted, không gọi API AI ngoài. Google Colab Tesla T4 được dùng cho huấn luyện, không phải API suy luận của website.

## 3. Danh sách 12 nhóm chức năng AI

| # | Chức năng | Cách web hỗ trợ | Đầu ra và cách diễn giải |
|---:|---|---|---|
| 1 | Khám phá KOC | Bộ lọc, bản đồ bong bóng phí–ER; chuyển sang followers–ER khi phí thiếu; mở hồ sơ, shortlist và bằng chứng bài đăng. | Số follower/ER và phạm vi bài đo có nguồn. Bản đồ này không phải bản đồ địa lý. |
| 2 | Gợi ý KOC theo brief | ViSoBERT gợi ý ngành; multilingual-E5 so brief với caption bài có nguồn; kết hợp điều kiện nghiệp vụ và loại hồ sơ không phù hợp. | Danh sách xếp theo độ tương đồng nội dung, kèm URL/bài đối chiếu. Điểm không phải xác suất Fit hay xác suất thành công. |
| 3 | Gợi ý KOC theo thương hiệu | Dùng nội dung brief và lịch sử cùng thương hiệu. Lượt từng vào shortlist chỉ dùng làm giải thích; outcome có nguồn mới được dùng điều chỉnh thứ hạng theo phân vị, tối đa 20%. | Nếu thiếu outcome thì chế độ cold-start giữ thứ tự theo brief và báo rõ. Không học từ campaign demo. |
| 4 | Phân tích hồ sơ KOC | Phân loại ngành/nội dung, phân tích sentiment mẫu bình luận, tính chỉ số đủ đầu vào và nêu mẫu được dùng. | Trụ cột nội dung và các chỉ số kèm số mẫu. PP/CES/sentiment theo miền KOC chưa có bộ gold độc lập để tuyên bố độ chính xác miền đích. |
| 5 | Rủi ro/an toàn thương hiệu | Luật nội dung, từ khóa/brand rules, tín hiệu NLP và bằng chứng liên quan được đưa ra để người dùng xem. | Cảnh báo, mức/lý do và nội dung chứng minh; con người quyết định. Chưa có gold độc lập để kết luận precision/recall phát hiện gian lận. |
| 6 | Dự báo hiệu quả và viral | ER/view lịch sử; ER model chỉ bật khi phiên bản và input qua điều kiện; CatBoost xếp hạng đà tăng view 18–30 giờ khi có hai snapshot phù hợp. | API trả coverage riêng. Pilot không trả final views, đơn hàng, doanh thu, ROAS hay xác suất viral. |
| 7 | Gợi ý kịch bản chiến dịch | Tạo tối đa ba phương án đội hình khác nhau bằng tối ưu rời rạc/heuristic; người dùng sửa, lưu và so sánh. | Phí thiếu được giữ null. Web có thể quy mô đội hình sang trung vị/P25–P75 lịch sử khi đủ mẫu; đây không phải forecast chiến dịch. |
| 8 | Hỗ trợ ngân sách | So ngân sách, giới hạn tỷ trọng/nhóm KOC và phí có nguồn; trên 25% cảnh báo, trên 40% loại khỏi gợi ý mặc định khi có campaign budget và phí tham khảo. | Danh sách loại kèm lý do; phí chưa xác nhận/không có vẫn được hỏi giá, không suy đoán theo follower. Không chặn shortlist thủ công. |
| 9 | Gợi ý viết caption/kịch bản | Qwen3 local tạo bản nháp tiếng Việt; người dùng sửa, kiểm nội dung và xác nhận lưu. | Caption hoặc kịch bản nháp; không tự đăng. Qwen là model pretrained, không phải model dự án tự fine-tune. |
| 10 | Kiểm tra brief/brand/compliance | Kiểm quy tắc bắt buộc, từ cần tránh, công bố hợp tác và một số tín hiệu nội dung. | Đạt/chưa đạt, lý do và bằng chứng để sửa; quyết định cuối thuộc người duyệt. |
| 11 | Học từ kết quả chiến dịch | Có nhập Actual, lưu ledger dự báo/actual, job đối chiếu sai lệch và ngưỡng đề nghị train lại. | Quy trình phần mềm đã có; chưa đủ số tuần dự báo/Actual đúng kỳ và đủ nguồn để kết luận model đã học/cải thiện. Không mô tả là vòng lặp đã chứng minh hiệu quả. |
| 12 | Hỗ trợ lập báo cáo | Template tóm tắt các dữ liệu đã xác nhận, nguồn, kỳ đo và phần thiếu. | Bản tóm tắt có thể truy nguyên; không tự tạo số liệu để lấp ô trống. |

Checklist chức năng ngày 26/12 ghi nhận **11/12 luồng người dùng đã kiểm end-to-end**. Luồng học từ Actual đã có thành phần và điều kiện theo dõi, nhưng chưa đủ outcome thật để nghiệm thu khả năng cải thiện mô hình. Mục 6 và 7 đã có UI/API; đầu ra dự báo chỉ được trả khi đủ điều kiện, còn thiếu thì giao diện hiển thị lịch sử hoặc lý do thiếu.

## 4. Dữ liệu và cách quản lý nguồn

### 4.1. Dữ liệu phân loại ngành

Snapshot phục vụ `v4` gồm **495 caption tiếng Việt, 329 tài khoản, 19 ngành**. Chia theo creator: **435 train / 32 validation / 28 test**. Một creator chỉ nằm trong một phần; có bước chuẩn hóa Unicode, loại bản trùng, chặn caption gần trùng với holdout và giới hạn số caption/creator. Tuy vậy validation/test cố định đã được dùng trong nhiều vòng phát triển, mỗi ngành chỉ có khoảng 1–2 mẫu test. Đây là benchmark phát triển nhỏ, chưa phải kiểm thử độc lập mới theo thời gian.

Các snapshot sau được lưu riêng: v5 có 505 caption/339 creator và v6 có 526 caption/357 creator, cùng validation 32/test 28. Không nhập nhầm kết quả của v5/v6 thành model đang phục vụ; v4 được giữ active vì kết quả test của v5/v6 thấp hơn.

### 4.2. Sentiment

Nguồn UIT-VSFC sau loại một mẫu trùng còn **16.174 câu**, chia **11.425 / 1.583 / 3.166**. Đây là phản hồi sinh viên, không phải bình luận KOC; benchmark đo năng lực trên dataset này nhưng không thay được gold test trên miền KOC. Lớp neutral là điểm cần thận trọng.

### 4.3. Pilot tăng trưởng view

Pilot CatBoost dùng ViTIED riêng, không trộn với snapshot phân loại 19 ngành. Dữ liệu gồm **3.762 cặp train/validation** và **293 cặp streaming test**, không trùng video ID. Mỗi cặp lấy hai lần snapshot cùng video cách nhau **18–30 giờ**; snapshot đầu không quá 30 ngày sau ngày đăng. Nhãn là `log1p(view_sau) - log1p(view_đầu)`. Nhãn top 20% được định nghĩa theo train để đánh giá xếp hạng tăng trưởng sớm, không được gọi là “viral probability”.

README ViTIED giới hạn cho nghiên cứu học thuật và repository chưa nêu license thương mại rõ. Vì vậy raw CSV không đưa vào Git, Supabase hay gói sản phẩm. Trong báo cáo, nêu đây là pilot học thuật, không hàm ý quyền dùng thương mại.

### 4.4. Dữ liệu KOC trên Supabase

Ảnh chụp coverage ngày 26/12/2026 ghi nhận:

| Chỉ số | Giá trị | Cách hiểu |
|---|---:|---|
| Hồ sơ trong danh bạ | 366 | Hồ sơ đang có trong dữ liệu dự án; không đồng nghĩa tất cả đã được xác minh độc lập về danh tính/hoạt động KOC. |
| Hồ sơ có follower và mốc ghi nhận | 366/366 | Có số tham chiếu kèm lịch sử/nguồn. |
| Hồ sơ có ER tính được từ lịch sử có nguồn | 366/366 | Không có nghĩa đều đủ mẫu 90 ngày hoặc có độ tin cậy như nhau. |
| ER trung bình giữa các hồ sơ | 2,80% | Trung bình hồ sơ, không phải ER gộp toàn bộ lượt xem. |
| Mẫu bài hợp lệ đã dùng cho ER | 934 | Tối đa 20 bài/hồ sơ theo cửa sổ và quy tắc chọn. |
| Có ít nhất một bài hợp lệ trong 90 ngày | 179/366 | Chỉ một phần danh bạ có bài mới trong cửa sổ. |
| Có ít nhất 10 bài hợp lệ trong 90 ngày | 26/366 | Ngưỡng được dùng để cân nhắc dự báo/độ tin cậy gần đây. |
| Hồ sơ phải dùng lịch sử cũ hơn thay cửa sổ 90 ngày | 340/366 | Giao diện cần ghi rõ fallback lịch sử. |
| Mẫu bài AF hợp lệ trong 90 ngày | 691 | AF yêu cầu các bộ đếm và follower phù hợp. |
| Có ít nhất một bài AF trong 90 ngày | 179/366 | Không thể điền AF cho mọi KOC từ follower đơn lẻ. |
| Có ít nhất 10 bài AF trong 90 ngày | 26/366 | Đạt ngưỡng mẫu gần đây. |
| Có caption công khai trong corpus AI | 365/366 | Tổng 1.638 caption đang truy xuất được. |
| Có bình luận công khai trong 90 ngày | 16/366 | Tổng cộng 511 bình luận; coverage chưa đủ để đại diện mọi KOC. |
| Có phí đã xác nhận | 0/366 | Không suy đoán phí từ lượng follower. |

ER chọn tối đa 20 bài gần nhất, lấy quan sát mới nhất trên mỗi bài và trung vị. ER công khai có thể tính từ `(like + comment + share) / view`; ER đầy đủ theo đặc tả còn cần `save`. AF cần view, like, comment, share và follower phù hợp. Nếu thiếu mẫu gần đây, hệ thống có thể trình bày mốc lịch sử với nhãn `history_fallback`; không gọi nó là 90-day-only. ER công khai trong bộ đếm hiện dùng ER3 nên cần ghi rõ khác ER4 trong SRS.

Đợt bổ sung từ các snapshot công khai đã đối chiếu thêm **431 quan sát bài** vào hồ sơ hiện có; các quan sát này được gắn nguồn và loại khỏi train NLP. 69 URL khác bị từ chối do metadata công khai không đạt yêu cầu. Không tạo profile mới chỉ từ tên hiển thị. CSV KOL.gov.vn có 2.333 dòng nhưng nhiều ô 0/trống, khác số lượng công bố trên trang và không có ngày đo từng dòng; do đó không nhập làm số liệu hiện hành hoặc dùng tính ER.

### 4.5. Kiểm soát dữ liệu

Luồng dữ liệu: thu thập/nhập → preview nguồn và thời điểm → kiểm xung đột/trùng → xác nhận nhập → rà nhãn → duyệt snapshot có audit → ký bundle huấn luyện. Không dùng cookie đăng nhập hoặc vượt challenge; dữ liệu không đạt nguồn, nội dung hay thời hạn bị loại. Dữ liệu chưa duyệt không được cộng vào snapshot hay metric.

## 5. Mô hình, thuật toán và thực nghiệm

### 5.1. ViSoBERT phân loại 19 ngành — model đang phục vụ v4

ViSoBERT dựa trên XLM-RoBERTa, được fine-tune toàn bộ encoder và đầu phân loại; dự án không đề xuất một kiến trúc ngôn ngữ mới. Dùng weighted cross-entropy với trọng số lớp tính từ tập train, AdamW, warmup tuyến tính, gradient accumulation, FP16 và early stopping/chọn checkpoint theo Macro-F1 validation.

| Tham số | Giá trị |
|---|---:|
| Nền tảng huấn luyện | Google Colab Tesla T4 |
| Seed | 42 |
| Learning rate | 3×10⁻⁵ |
| Batch size / accumulation | 16 / 2, effective batch 32 |
| Max sequence length | 128 |
| Optimizer / weight decay | AdamW / 0,01 |
| Warmup / gradient clipping | 0,1 / 1,0 |
| Precision | FP16 |
| Epoch đã chạy / epoch được chọn | 9 / 7 |
| Thời gian train ghi nhận | 61,10 giây trên T4 |

Kết quả v4: **validation Macro-F1 82,81%; test Accuracy 85,71%; test Macro-F1 80,35% (24/28 mẫu đúng)**. So sánh trên cùng benchmark phát triển: TF-IDF char n-gram + Logistic Regression đạt validation Macro-F1 77,02%, test Macro-F1 71,40%; multilingual-E5 đóng băng + Logistic Regression đạt validation Macro-F1 70,88% (không có test result tương ứng trong bảng đã xuất). Mẫu test 28 rất nhỏ; khoảng Wilson 95% của accuracy được báo cáo là 68,51%–94,30%, chỉ minh họa bất định Accuracy, không phải khoảng tin cậy Macro-F1 hay xác suất model.

v6 đạt validation Macro-F1 87,37% nhưng test Accuracy 78,57% và Macro-F1 72,28%; vì test phát triển giảm, **không thay v4 bằng v6**. Điều này minh họa validation tăng không đảm bảo tổng quát hóa tốt hơn. Cần holdout độc lập mới, nhiều seed và đánh giá theo creator/thời gian trước khi kết luận cải thiện.

### 5.2. ViSoBERT sentiment

Model ViSoBERT fine-tune trên UIT-VSFC bằng Tesla T4. Tham số chính: seed 42, learning rate 2×10⁻⁵, batch 16, accumulation 2, effective batch 32, max length 128, AdamW, FP16; epoch chọn 4/5. Kết quả dataset: validation Macro-F1 86,13%; test Accuracy 93,65%, test Macro-F1 82,85%. Đây là kết quả trên UIT-VSFC; không được trình bày như accuracy trên bình luận KOC vì miền dữ liệu khác và dự án chưa có gold KOC độc lập/đo đồng thuận người gán nhãn.

### 5.3. Ghép KOC bằng multilingual-E5

`multilingual-e5-small` giữ encoder cố định; dùng tiền tố query/passage và L2 normalization. Với mỗi KOC, điểm nội dung lấy trung bình tối đa ba cosine cao nhất giữa brief và caption có URL/nguồn. Từ đó kết hợp bộ lọc nghiệp vụ và giải thích bài đăng. Đây là **độ tương đồng/utility để xếp thứ tự**, không phải xác suất fit, hiệu quả, chuyển đổi hay unique reach. Chưa có bộ cặp brief–KOC được gán relevance độc lập đủ để báo Precision@K/NDCG@K của ranker học outcome.

Gợi ý thương hiệu chỉ điều chỉnh thứ tự khi outcome có nguồn, kỳ đo hợp lệ và đủ ít nhất hai KOC trong cùng chiến dịch để tính phân vị. Trọng số điều chỉnh tối đa 20%. QA chiến dịch demo trả HTTP 200 nhưng `cold_start=true`, không dùng campaign demo hoặc outcome giả.

### 5.4. Tối ưu đội hình và ngân sách

Khi có phí, bài toán chọn KOC có thể biểu diễn bằng biến nhị phân `xᵢ`, tối đa hóa tổng utility với ràng buộc ngân sách, số lượng và cơ cấu ngành/tỷ trọng. Dynamic programming làm trên lưới chi phí rời rạc: phí làm tròn lên, ngân sách làm tròn xuống để tránh vượt trần. Các phương án đa dạng bổ sung dùng heuristic. Đây không phải nghiệm tối ưu liên tục trên mọi giá trị.

Nếu phí chưa biết, hệ thống vẫn có thể đề xuất shortlist/hỏi giá nhưng để tổng phí/phần dư là chưa xác định. Kịch bản là bản nháp có thể sửa; ngân sách là trần nhập, không phải chi phí chốt hoặc dự báo doanh thu. Người dùng tự xác nhận shortlist và người có thẩm quyền duyệt nghiệp vụ.

### 5.5. CatBoost xếp hạng tăng trưởng view sớm

CatBoost GPU regression được train trên Tesla T4; chọn depth 6, 168 iterations, learning rate 0,05, L2 3, seed 42. Target là thay đổi log-view giữa hai snapshot 18–30 giờ. Mục tiêu runtime chỉ là thứ tự đà tăng rất sớm khi đầu vào đủ.

| Tập / phương pháp | Precision top 20% | Recall top 20% | MAE log-growth | RMSE | R² |
|---|---:|---:|---:|---:|---:|
| Validation — CatBoost | 0,551 | 0,551 | 0,1023 | 0,2853 | 0,366 |
| Validation — xếp theo ER hiện tại | 0,236 | 0,236 | — | — | — |
| Validation — xếp theo view hiện tại | 0,118 | 0,118 | — | — | — |
| Validation — median growth baseline | — | — | 0,0985 | 0,3676 | −0,053 |
| Streaming test — CatBoost | 0,847 | 0,427 | 0,1369 | 0,3925 | −0,076 |
| Streaming test — xếp theo ER hiện tại | 0,441 | 0,222 | — | — | — |
| Streaming test — xếp theo view hiện tại | 0,271 | 0,137 | — | — | — |

Trên streaming test, tỷ lệ mẫu dương theo ngưỡng train là 39,93%, khác validation khoảng 20%; vì vậy precision cao không chứng minh hiệu quả ổn định. MAE validation của CatBoost còn cao hơn median baseline. Chỉ diễn giải như pilot ranking; không xuất final views, ER campaign, đơn, doanh thu, ROAS hay xác suất viral. Trong QA shortlist thật ngày 26/12, 0/5 KOC có bộ snapshot đủ để pilot chấm; 1/12 hồ sơ đầu danh bạ đủ 20 bài đầu vào. Model active nhưng coverage sản phẩm thấp.

### 5.6. Qwen tạo nội dung và luật kiểm tra

Writer dùng `Qwen3-4B-Instruct-2507-GGUF`, quantization `Q4_K_M`, chạy CPU qua llama.cpp. Đây là model pretrained, chưa fine-tune trên dữ liệu dự án và không được train bằng GPU. Prompt chỉ nhận brief/brand context được cấp quyền, không nhận JWT/secret. QA demo đo 23,86 giây cho caption và 50,84 giây cho video script; hai lần đo không phải benchmark độ trễ toàn miền. Kết quả chỉ là nháp, được user sửa/kiểm/lưu, không tự đăng.

Kiểm nội dung kết hợp brand rules, luật NLP và các tín hiệu model/caption; kết quả cho biết mục cần rà và bằng chứng, không tự duyệt. Chưa có bộ benchmark độc lập cho compliance, intent, fraud hoặc sentiment trên miền KOC.

## 6. Kết quả QA sản phẩm

- Regression backend/AI ghi nhận **792 passed, 0 failed**, còn một cảnh báo deprecation Starlette/httpx. Đây là số ca kiểm thử phần mềm, không phải accuracy AI.
- Rà giao diện bốn vai trò ở 1440 px và 390 px. Audit 200 trạng thái trang trên dữ liệu test cô lập: 0 lỗi cắt/chồng/tràn và 0 lỗi JavaScript; không ghi vào database ngoài. Khám phá KOC trên Supabase thật hiển thị danh sách/bản đồ, hồ sơ và sáu tab chi tiết.
- QA Marketing trên Supabase thật kiểm brief → gợi ý 10 KOC từ 260 bài có nguồn; 10 kết quả có URL bằng chứng. Một hồ sơ không có bài gốc bị loại khỏi kết quả. Shortlist, hai phương án kịch bản, lưu nháp và luồng writer được mở/kiểm.
- Content writer tạo, sửa, kiểm và lưu draft caption/video script; content check trả HTTP 200. Không đăng nội dung.
- Ô nhập tiền dùng dấu chấm ngăn cách hàng nghìn và preset chọn nhanh; form gửi đúng đơn vị số theo backend.
- API forecast thật trả HTTP 200 và xử lý 5/5 KOC shortlist: 5/5 có ER/view lịch sử, 0/5 có forecast ER đủ điều kiện, 0/5 đủ input viral. Màn kịch bản QA hiển thị ER lịch sử trung vị 1,44% trên 5 KOC, mốc lịch sử 103.500 view và 360 tương tác; đây là phép tổng hợp lịch sử, không phải forecast. Không có nguồn giao dịch đủ điều kiện để tính đơn, doanh thu hay ROAS.

## 7. Kết luận có thể dùng trong báo cáo

KOC.AI đã tích hợp các luồng AI vào nghiệp vụ web theo hướng người dùng có thể xem nguồn, lý do và trạng thái dữ liệu; AI hỗ trợ nhưng không tự quyết định quyền, duyệt, ngân sách hoặc xuất bản. Phân loại ngành ViSoBERT v4 là model supervised đang phục vụ sau khi so sánh với TF-IDF và E5 trên benchmark phát triển. Sentiment được fine-tune và đánh giá trên UIT-VSFC nhưng cần kiểm chứng thêm ở miền KOC. Ghép KOC hiện là semantic retrieval có giải thích, chưa phải ranker học từ hiệu quả chiến dịch. CatBoost là pilot xếp hạng tăng trưởng view rất sớm, coverage production thấp và chưa là forecast campaign. Qwen được dùng local để soạn nháp, không phải model dự án tự huấn luyện.

Do outcome campaign, phí xác nhận và bình luận KOC còn thưa, hệ thống áp dụng điều kiện đầu vào và ghi rõ khi chỉ có lịch sử. Cách xử lý này giúp tránh biến thiếu dữ liệu thành số 0 hoặc số giả. Kết quả thực nghiệm cần được đọc trong quy mô benchmark nhỏ và phạm vi nguồn nêu ở trên.

## 8. Tài liệu tham khảo gợi ý

Danh sách dưới đây theo số tham chiếu của tài liệu AI, độc lập với số tham chiếu đang dùng ở Chương 1–4. Khi ghép vào báo cáo hoàn chỉnh, hãy đánh lại số theo một danh mục chung.

1. Nguyen, N., Phan, T., Nguyen, D.-V., & Nguyen, K. (2023). *ViSoBERT: A Pre-Trained Language Model for Vietnamese Social Media Text Processing*. EMNLP, 5191–5207. https://aclanthology.org/2023.emnlp-main.315/
2. Wang, L. et al. (2024). *Multilingual E5 Text Embeddings: A Technical Report*. arXiv:2402.05672. https://arxiv.org/abs/2402.05672
3. Nguyen, K. V. et al. (2018). *UIT-VSFC: Vietnamese Students’ Feedback Corpus for Sentiment Analysis*. KSE. https://ieeexplore.ieee.org/document/8573337
4. scikit-learn 1.6, `LogisticRegression`. https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html
5. scikit-learn 1.6, `TfidfVectorizer`. https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html
6. UIT NLP, model card ViSoBERT. https://huggingface.co/uitnlp/visobert
7. intfloat, `multilingual-e5-small`. https://huggingface.co/intfloat/multilingual-e5-small
8. UIT NLP, UIT-VSFC dataset. https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback
9. Qwen Team, `Qwen3-4B-Instruct-2507`. https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507
10. Unsloth, GGUF Q4_K_M distribution. https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF
11. ggml-org, llama.cpp release b13708. https://github.com/ggml-org/llama.cpp/releases/tag/b13708
12. Cục Thông tin điện tử và Chuyển đổi số, dữ liệu KOLs/MCN/Influencers. https://kol.gov.vn/data/kol
13. Ho, M. N. et al. (2025). *ViTIED: A Vietnamese TikTok Influencer Engagement Dataset and Big Data-Driven Predictive Framework*. RIVF 2025. https://ieeexplore.ieee.org/abstract/document/11365168
14. Prokhorenkova, L. et al. (2018). *CatBoost: unbiased boosting with categorical features*. NeurIPS. https://proceedings.neurips.cc/paper_files/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html

## 9. Nguồn nội bộ cần đọc khi viết

- `docs/AI_EXPERIMENT_REPORT.md` — cấu hình, runs, so sánh model và references.
- `docs/AI_FUNCTION_CHECKLIST.md` — 12 nhóm chức năng và QA gần nhất.
- `docs/AI_V16_COVERAGE.md` — đối chiếu prototype v16 với web hiện tại.
- `docs/AI_DATASET_DECISIONS.md` — quyết định dataset, quyền và domain mismatch.
- `docs/reports/ai/koc_data_coverage_20261226.md` — số liệu coverage KOC trên Supabase.
- `docs/reports/ai/viral_momentum_pilot_20261226.md` — protocol và metric CatBoost pilot.
- `docs/reports/ai/forecast_scenarios_live_qa_20261226.md` — QA forecast/kịch bản thật.
- `docs/AI_DELIVERY_STATUS.md` — trạng thái bàn giao web mới nhất.
- `docs/AI_CHAPTER3_IMPLEMENTATION_AUDIT_20261226.md` — đối chiếu từng mục Chương 3 với code và thay đổi bổ sung.

## 10. Prompt gợi ý gửi ChatGPT cùng tài liệu này

> Dựa trên báo cáo đồ án KOC.AI và tài liệu nền AI đính kèm, hãy viết/hoàn thiện Chương 7 “Kết quả”, đặc biệt các mục 7.1–7.6, bằng tiếng Việt học thuật, thống nhất thuật ngữ với Chương 1–4. Dùng các số liệu, tên model, công thức và tài liệu tham khảo trong hồ sơ AI; không tự thêm số liệu hoặc khẳng định ngoài nguồn. Thay các đoạn cũ còn ghi “chưa huấn luyện” và hai bảng placeholder bằng kết quả thực tế. Tách rõ model fine-tune, pretrained model, thuật toán nghiệp vụ; phân biệt kết quả benchmark với coverage trên dữ liệu sản phẩm; phân biệt lịch sử với dự báo. Viết rõ giới hạn do tập test 28 mẫu, domain mismatch của UIT-VSFC, coverage thấp của pilot viral, thiếu gold KOC/outcome campaign, và rằng bộ đếm pytest không phải độ chính xác model. Đề xuất cập nhật các câu liên quan ở Chương 2–4 để không mâu thuẫn với trạng thái cập nhật 26/12/2026. Giữ phần trình bày sản phẩm theo hướng các luồng web đã được tích hợp; chỉ gọi một đầu ra là dự báo/đã nghiệm thu khi hồ sơ cung cấp bằng chứng tương ứng. Không nói Qwen được train riêng, không gọi E5 cosine là xác suất thành công, không gọi CatBoost là xác suất viral, không bịa số phí/doanh thu/ROAS.
