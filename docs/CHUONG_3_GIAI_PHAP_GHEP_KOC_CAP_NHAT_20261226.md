# CHƯƠNG 3. GIẢI PHÁP GHÉP KOC THEO BRIEF CHIẾN DỊCH

*Bản cập nhật theo code và dữ liệu web ngày 26/12/2026. Có thể dùng thay phần Chương 3 cũ trong báo cáo; khi ghép vào bản cuối, đánh lại số tài liệu tham khảo theo danh mục chung.*

Chương này trình bày bài toán ghép KOC với brief chiến dịch, nguồn và cách chuẩn bị dữ liệu, mô hình xử lý văn bản, các chỉ số ER, AF, PP, CES, PF, công thức Fit, cách xếp hạng và giải thích. Nội dung phân biệt luồng đang chạy trên web với đầu ra chỉ được dùng khi dữ liệu đạt điều kiện.

## 3.1. Phát biểu bài toán và kiến trúc tổng quan

### 3.1.1. Phát biểu bài toán

Cho brief chiến dịch (b) và tập hồ sơ KOC (K=\{k_1,k_2,\ldots,k_n\}\). Brief có thể chứa mục tiêu, sản phẩm, ngành hàng, nhóm khán giả, nền tảng, phong cách, ngân sách và điều kiện bắt buộc. Hồ sơ KOC có thông tin nền tảng, ngành, follower, nội dung đã quan sát, chỉ số tương tác, phí tham khảo và lịch sử hợp tác nếu có.

Hệ thống cần tìm các hồ sơ đáp ứng điều kiện bắt buộc, đối chiếu nội dung có nguồn với brief, hiển thị căn cứ và hỗ trợ người dùng lập shortlist/kịch bản. Khi đủ bốn thành phần AF, PP, CES và PF, hệ thống tính Fit trong thang 0–100 theo mục tiêu chiến dịch. Nếu thiếu bất kỳ thành phần nào, Fit để trống; không thay thành phần thiếu bằng 0 và không chia lại trọng số.

Trong triển khai hiện tại, khám phá KOC xếp hạng theo độ tương đồng nội dung E5 và bộ lọc nghiệp vụ. Fit là điểm tổng hợp riêng trên panel phân tích hồ sơ và chỉ có thể được tính khi đủ bốn yếu tố. Vì model dự báo ER chưa đủ điều kiện phục vụ, PF và Fit của dữ liệu live hiện thường để trống. Do đó cosine dùng trong khám phá không được gọi là Fit hay xác suất thành công. Kết quả chỉ hỗ trợ quyết định; Nhân viên Marketing lựa chọn KOC và người có thẩm quyền quyết định duyệt.

**Bảng 3.1. Đầu vào và đầu ra của bài toán**

| Loại | Dữ liệu | Vai trò trong hệ thống |
|---|---|---|
| Brief | Mục tiêu, sản phẩm, ngành, khán giả, nền tảng, phong cách, ngân sách | Tạo truy vấn ngữ nghĩa và điều kiện lọc |
| Hồ sơ KOC | Nền tảng, ngành, follower, khu vực, phí tham khảo, trạng thái quan hệ | Lọc ứng viên và giải thích chi phí |
| Bài đăng | Caption, URL nguồn, ngày đăng/ngày đo, view, like, comment, share, save | Đối chiếu nội dung; tính chỉ số khi đủ bộ đếm |
| Bình luận | Nội dung, URL/ngày quan sát nếu có | Phân tích sentiment và tín hiệu cộng đồng trên mẫu |
| Kết quả hợp tác | Actual có nguồn và kỳ đo, gắn với KOC/chiến dịch | Làm dữ liệu outcome cho forecast hoặc xếp hạng thương hiệu khi đủ |
| Đầu ra | KOC được sắp theo nội dung; chỉ số và Fit có điều kiện; bằng chứng; cảnh báo phí | Hỗ trợ lựa chọn và kiểm tra, không tự duyệt |

### 3.1.2. Kiến trúc tổng quan

Luồng xử lý có năm phần: (1) thu thập/nhập và duyệt dữ liệu; (2) biểu diễn văn bản và truy hồi nội dung; (3) tính chỉ số quan sát và đặc trưng AI; (4) tổng hợp/ràng buộc theo brief, mục tiêu và chi phí; (5) trả kết quả cùng nguồn, thời điểm, phạm vi mẫu và lý do thiếu.

Giao diện web tiếng Việt gửi yêu cầu tới backend FastAPI. Backend xác nhận người dùng, doanh nghiệp, quyền và dữ liệu được phép truy cập trước khi gọi model hoặc hàm nghiệp vụ. Supabase PostgreSQL lưu hồ sơ, quan sát bài đăng, campaign, Actual, dataset snapshot và phiên bản model. Model ngành, sentiment, E5 và CatBoost được chạy trong runtime của dự án; Qwen dùng local cho chức năng tạo nháp. Huấn luyện ViSoBERT và CatBoost được thực hiện trên Google Colab Tesla T4. Kết quả AI không tự thay đổi shortlist, phê duyệt hoặc quyền truy cập.

**Hình 3.1. Kiến trúc xử lý ghép KOC của KOC.AI**
Brief → lọc phạm vi → E5 đối chiếu caption có nguồn → tính ER/AF và phân tích PP/CES → kiểm điều kiện PF → Fit nếu đủ bốn yếu tố → giải thích, cảnh báo phí và người dùng xác nhận.

**Hình 3.2. Quy trình tạo dataset phân loại có phiên bản**
Nguồn caption → kiểm URL/ngôn ngữ/trùng lặp → rà và xác nhận nhãn → tách theo creator → snapshot có digest → Colab T4 train/validation → đánh giá test phát triển → kiểm runtime và đăng ký version.

**Hình 3.3. Quy trình chọn bài và tính ER/AF**
Quan sát có nguồn → chọn observation mới nhất mỗi post → lọc thời điểm/bộ đếm → tối đa 20 bài → median ER và AF thô → percentile trong cohort đủ điều kiện.

**Bảng 3.2. Mức độ triển khai các thành phần**

| Thành phần | Trạng thái cập nhật 26/12/2026 |
|---|---|
| Nhập/thu thập, kiểm nguồn, snapshot và duyệt nhãn dataset | Đã triển khai; dữ liệu mới phải qua kiểm soát nguồn và snapshot |
| ER trung vị, AF thô và phân vị cohort | Đã triển khai; có số mẫu/cửa sổ, history fallback được đánh dấu |
| E5 retrieval và bài đăng bằng chứng | Đã tích hợp vào khám phá/gợi ý KOC |
| Phân loại ngành | ViSoBERT v4 đang phục vụ; 19 ngành; benchmark phát triển nhỏ |
| PP và CES | Có công thức; analyzer tính trên mẫu quan sát khi đủ đầu vào |
| PF | Hợp đồng đầu ra/điều kiện có trong code; model ER forecast chưa đạt điều kiện live |
| Fit | Công thức, bộ trọng số và chính sách thiếu dữ liệu đã có; Fit live null nếu thiếu một yếu tố |
| Contrib | Hàm số học hỗ trợ `w × (điểm KOC − trung bình nhóm)`; UI chỉ hiển thị khi có đủ Fit và trung bình bốn yếu tố |
| CatBoost tăng trưởng view sớm | Pilot GPU đã huấn luyện; chỉ chấm khi đủ hai snapshot và feature nguồn |
| Xếp hạng theo outcome brief–KOC | Chưa có relevance/outcome gold độc lập để huấn luyện hoặc báo Precision@K/NDCG@K |

## 3.2. Thu thập và chuẩn bị dữ liệu

### 3.2.1. Nguồn dữ liệu và quy tắc provenance

Dữ liệu sản phẩm đến từ hồ sơ KOC và bài đăng công khai được nhập/quan sát theo luồng có ghi nguồn, thời điểm đăng, thời điểm quan sát và mã bài. Bình luận chỉ là mẫu đã thu thập; không được xem là đại diện đầy đủ cho khán giả. Actual chiến dịch chỉ có ý nghĩa huấn luyện khi có kỳ đo, nguồn, KOC và campaign tương ứng.

Quy trình gồm: preview nguồn → kiểm URL, tuổi dữ liệu, trùng lặp và trường bắt buộc → xác nhận nhập → rà nhãn → duyệt dataset snapshot → lưu version/digest. Trường chưa biết giữ null, không chuyển thành 0. Dữ liệu mới không tự tham gia train cho tới khi qua bước duyệt snapshot. Dữ liệu demo bị loại khỏi huấn luyện và outcome. CSV KOL.gov.vn [26] được kiểm tra schema nhưng không nhập thành số hiện hành vì nhiều dòng thiếu/0 và không có ngày đo theo từng dòng. Dữ liệu ViTIED chỉ dùng cho pilot nghiên cứu tăng trưởng view; không trộn vào corpus phân loại ngành production và không phân phối raw CSV do hạn chế quyền sử dụng nêu trong nguồn.

**Bảng 3.3. Quy tắc chuẩn bị dữ liệu phân loại ngành**

| Quy tắc | Cách thực hiện |
|---|---|
| Văn bản | Chuẩn hóa Unicode; loại nội dung rỗng/không đủ thông tin và dữ liệu không phù hợp |
| Trùng lặp | Khử trùng theo nội dung/ID và kiểm tra caption gần trùng với holdout |
| Nhãn | Nhãn ngành được rà soát trước khi duyệt; không coi hashtag đơn lẻ là bằng chứng đầy đủ |
| Tách tập | Theo creator để một creator chỉ nằm trong một tập |
| Snapshot v4 | 495 caption, 329 tài khoản, 19 ngành; 435 train, 32 validation, 28 test |
| Diễn giải | Holdout nhỏ được dùng nhiều vòng phát triển; chưa phải đánh giá độc lập mới theo thời gian |

### 3.2.2. Tập dữ liệu phân loại ngành

Model phân loại ngành đang phục vụ là ViSoBERT v4, dùng 495 caption của 329 creator/tài khoản thuộc 19 ngành. Tập được tách theo creator: 435 mẫu train, 32 validation và 28 test. Snapshot v5/v6 được lưu tách riêng để giữ lịch sử thí nghiệm; không thay v4 chỉ vì validation tăng. V6 đạt test Macro-F1 thấp hơn v4 nên chưa được phát hành thay thế.

Ngoài snapshot ngành, sentiment dùng UIT-VSFC sau khi loại một mẫu trùng: 16.174 câu, chia 11.425/1.583/3.166. Đây là phản hồi sinh viên, không phải comment KOC. ViTIED [24] dành riêng cho pilot đà tăng view; ba tập có mục tiêu và quyền sử dụng khác nhau, không gộp làm một dataset.

### 3.2.3. Coverage dữ liệu KOC trên web

Ảnh chụp Supabase ngày 26/12/2026 ghi nhận 366 hồ sơ trong danh bạ. 366/366 có follower và ER tham chiếu từ nguồn/lịch sử; tuy vậy chỉ 179/366 có ít nhất một bài ER hợp lệ trong 90 ngày và 26/366 có ít nhất 10 bài trong cửa sổ đó. 340/366 hồ sơ dùng lịch sử cũ hơn do thiếu ngưỡng bài gần đây. Có 934 mẫu bài ER, 691 mẫu bài AF 90 ngày; 16/366 hồ sơ có bình luận công khai gần đây, tổng cộng 511 bình luận. Phí đã xác nhận là 0/366.

Các con số trên mô tả coverage tại ngày chụp, không chứng minh mọi profile là KOC đã xác thực độc lập, cũng không làm cho các hồ sơ có ít bài trở thành dự báo đáng tin cậy. Dữ liệu mới được lưu có provenance; 431 quan sát bài bổ sung gần nhất được loại khỏi train NLP.

## 3.3. Học và truy hồi thông tin văn bản

### 3.3.1. Tiền xử lý và tạo truy vấn

Brief được giữ trong phạm vi doanh nghiệp và chuyển thành truy vấn ngữ nghĩa. Hệ thống lấy tối đa 20 caption có URL bài đăng nguồn cho mỗi hồ sơ thuộc tập candidate được xét. Caption và bài đăng được giữ nguyên ngữ cảnh tiếng Việt, gồm hashtag/biểu tượng khi có; không tự dịch hoặc bổ sung nội dung không có trong nguồn. Hồ sơ chỉ có bio nhưng không có bài đăng gốc không được xếp hạng theo nội dung.

### 3.3.2. Multilingual-E5 và độ tương đồng

KOC.AI dùng multilingual-E5-small với encoder đóng băng, tiền tố `query:` cho brief và `passage:` cho caption, chuẩn hóa vector L2 [17]. Với caption (d_j), độ tương đồng là cosine; điểm được chặn trong đoạn ([0,1]):

**Sim(b, dⱼ) = min(1, max(0, cos(e_b, e_dⱼ))) (3.1)**

Điểm nội dung của một KOC là trung bình tối đa ba cosine cao nhất trong các bài có nguồn đã đối chiếu. Điểm này giúp tìm nội dung liên quan và giải thích bằng URL/caption; nó không phải xác suất fit, hiệu quả chiến dịch hay unique reach. Encoder không được fine-tune bằng outcome KOC trong dự án.

**Bảng 3.4. Phương án biểu diễn văn bản**

| Phương án | Vai trò | Kết quả/giới hạn |
|---|---|---|
| BM25 [11] | Baseline từ khóa | Chưa có bộ relevance brief–KOC độc lập để so NDCG@K |
| TF-IDF char n-gram + Logistic Regression [23] | Baseline phân loại 19 ngành | Macro-F1 test v4 71,40% trên holdout phát triển |
| Multilingual-E5 đóng băng [17] | Retrieval brief–caption và baseline đặc trưng phân loại | Dùng top-3 cosine; không có test ranking gold riêng |
| ViSoBERT [21] | Phân loại caption 19 ngành và sentiment | Fine-tune theo tác vụ; không phải model embedding mới do dự án đề xuất |
| PhoBERT [18] | Phương án pretrained tiếng Việt được khảo sát | Không phải encoder đang dùng cho ranking KOC |

### 3.3.3. Phân loại ngành, tính nhất quán và cảm xúc

ViSoBERT được fine-tune cho phân loại 19 ngành và gợi ý ngành/ phân tích caption. Trên tập quan sát của một KOC, (Cons) được tính là tỷ lệ caption được model gán cùng ngành mục tiêu trong số caption đã phân tích. Đây là độ nhất quán trên mẫu lấy được, không khẳng định đã bao phủ đủ 12 tháng.

Model sentiment được fine-tune trên UIT-VSFC [22]. Trong phân tích KOC, tỷ lệ tích cực/tiêu cực/trung tính được tính trên bình luận có nội dung đã thu thập. Điểm sentiment chuẩn hóa được tính từ tỷ lệ tích cực và tiêu cực; trung tính vẫn nằm trong mẫu số. Chưa có gold bình luận KOC độc lập hoặc phép đo đồng thuận nhiều người gán nhãn nên metric UIT-VSFC không được diễn giải thành độ chính xác trên comment KOC.

## 3.4. Đặc trưng hiệu quả, nội dung và rủi ro

### 3.4.1. Chọn mẫu bài và thời điểm đo

Với mỗi bài chỉ dùng bản quan sát mới nhất không vượt thời điểm tính; tối đa 20 bài mới nhất trong cửa sổ 90 ngày. Bài demo, bài có thời gian tương lai, nguồn không hợp lệ, view bằng 0 hoặc thiếu bộ đếm cần thiết không được dùng cho phép tính tương ứng. Nếu chưa có ít nhất 10 bài công khai hợp lệ trong 90 ngày, web có thể hiển thị chỉ số từ lịch sử có nguồn và gắn `history_fallback`. Giá trị fallback được ghi là mốc lịch sử, không phải thống kê riêng của 90 ngày.

### 3.4.2. Tỷ lệ tương tác ER

ER đầy đủ theo SRS cho bài (v) là:

**ERᵥ = (likesᵥ + commentsᵥ + sharesᵥ + savesᵥ) / viewsᵥ (3.2)**

**ER4 (%) = 100 × medianᵥ(ERᵥ) (3.3)**

ER dùng trung vị để giảm ảnh hưởng của bài đột biến. Nền tảng không có `saves` không được tự gán saves bằng 0 để tạo ER đầy đủ. Web còn hiển thị ER công khai ER3 từ like/comment/share khi đủ ba bộ đếm và view; cần phân biệt ER3 này với ER4 theo SRS. Giao diện trình bày số bài có mẫu ER và phạm vi thời gian.

### 3.4.3. Hệ số khuếch đại AF

Với bài (v), hệ số tương tác có trọng số và độ phủ follower được định nghĩa:

**Aᵥ = (3 × sharesᵥ + 2 × commentsᵥ + likesᵥ) / viewsᵥ (3.4)**
**Xᵥ = min(10, viewsᵥ / followersᵥ) (3.5)**
**AF_raw = medianᵥ(Aᵥ) × [1 + ln(1 + medianᵥ(Xᵥ))] (3.6)**

Followers ưu tiên giá trị đo tại thời điểm bài đăng; số follower bằng 0 là không hợp lệ cho tỷ lệ. (AF_{raw}) được đổi thành phân vị trung hạng trong cohort:

**PR(x) = 100 × [N(<x) + 0,5 × N(=x)] / N; AF = PR(AF_raw) (3.7)**

Cohort đối chiếu theo ngành, nền tảng và bậc follower (dưới 10K; 10K–dưới 100K; 100K–dưới 500K; từ 500K), cần tối thiểu hai hồ sơ có AF. Đây chỉ là ngưỡng tính, không bảo đảm cohort đại diện.

### 3.4.4. Passion Point (PP) và Content Creation Score (CES)

Điểm phù hợp/nhất quán nội dung:

**PP = 100 × (0,50 × Sim + 0,30 × Cons + 0,20 × Sent) (3.8)**

Trong triển khai analyzer, Sim là trung bình top-3 cosine đã chặn về 0–1; Cons là tỷ lệ caption cùng ngành mục tiêu trong mẫu; Sent dùng sentiment chuẩn hóa từ bình luận đã thu thập. Nếu thiếu caption, ngành được hỗ trợ hoặc bình luận, PP được để null.

Điểm chất lượng/hoạt động nội dung:

**CES = 100 × [0,35 × Q + 0,25 × Scmt + 0,20 × (1 − DR) + 0,20 × Act] (3.9)**

Trong đó (Q=PR(ER_{KOC})/100), (Scmt=(positive-negative+1)/2), (DR=1-\frac{caption\ distinct\ sau\ chuẩn\ hóa}{caption\ quan\ sát}), và (Act=\min(1,số\ bài\ trong\ 90\ ngày/12)). DR hiện phát hiện trùng văn bản sau chuẩn hóa trên mẫu, không phát hiện video/hình ảnh giống nhau hoặc đạo nội dung. Mẫu bình luận không đại diện mặc nhiên toàn bộ khán giả. Thiếu một đầu vào thì CES để null.

**Bảng 3.5. Ý nghĩa các thành phần PP và CES**

| Thành phần | Cách lấy | Giới hạn |
|---|---|---|
| Sim | Top-3 cosine E5 brief–caption có nguồn | Điểm liên quan, chưa hiệu chuẩn thành xác suất |
| Cons | Tỷ lệ caption được gán cùng ngành mục tiêu | Chỉ trên mẫu quan sát, chưa chứng minh đủ 12 tháng |
| Sent/Scmt | Tỷ lệ sentiment từ comment có nội dung | UIT-VSFC khác miền KOC; chưa có gold KOC |
| Q | Phân vị ER trong cohort, chuẩn hóa 0–1 | Cohort nhỏ và ER có thể dùng history fallback |
| DR | Tỷ lệ caption trùng chính xác sau chuẩn hóa | Không phải phát hiện sao chép đa phương tiện |
| Act | Số bài gần đây chia 12 và chặn ở 1 | Dựa trên bài ghi nhận, không bảo đảm đủ toàn bộ hoạt động |

### 3.4.5. Hiệu quả dự báo PF

Theo thiết kế, PF là phân vị của ER được dự báo cho cùng horizon bảy ngày và cohort phù hợp:

**ER_pred = model_ER(feature_KOC, brief, điều_kiện); PF = PR(ER_pred) (3.10)**

ER lịch sử không được đổi tên thành PF. Pipeline chỉ được dùng feature trước thời điểm outcome; cần split theo thời gian, tránh kỳ chồng lặp, loại demo và so với baseline lịch sử. Tại ngày 26/12/2026 chưa có model ER forecast được nghiệm thu/đủ coverage để cấp PF live. Vì vậy PF để null. CatBoost đang active là pilot xếp hạng tăng view sớm 18–30 giờ giữa hai snapshot; target và horizon khác ER campaign bảy ngày nên không thay thế PF.

### 3.4.6. Rủi ro chi phí

Phí được xem riêng ngoài Fit. Khi campaign có ngân sách dương và hồ sơ có phí tham khảo, tỷ lệ phí trên ngân sách trên 25% tạo cảnh báo; trên 40% thì bị loại khỏi gợi ý mặc định. KOC bị loại được trả kèm lý do để người dùng kiểm tra. Phí chưa biết không bị đoán; shortlist thủ công không bị chặn. Ngưỡng dùng phí tham khảo, chưa phải hợp đồng hoặc chi phí chốt.

## 3.5. Kết hợp đặc trưng, xếp hạng và giải thích

### 3.5.1. Công thức tính điểm

Khi có đủ bốn điểm hợp lệ trên thang 0–100:

**Fit = w_AF × AF + w_PP × PP + w_CES × CES + w_PF × PF (3.11)**

**Bảng 3.6. Trọng số khởi tạo theo mục tiêu chiến dịch**

| Mục tiêu | AF | PP | CES | PF |
|---|---:|---:|---:|---:|
| Cân bằng | 30% | 25% | 25% | 20% |
| Nhận biết | 40% | 15% | 20% | 25% |
| Cân nhắc | 15% | 30% | 35% | 20% |
| Chuyển đổi | 15% | 20% | 20% | 45% |
| Duy trì | 10% | 40% | 25% | 25% |

Trọng số khởi tạo theo đặc tả, chưa hiệu chỉnh bằng outcome. Mục tiêu ngoài bảng dùng Cân bằng và được đánh dấu. Nếu thiếu bất kỳ AF, PP, CES hoặc PF nào thì `Fit=null`; không chia lại trọng số. Do PF chưa đủ điều kiện trên dữ liệu live hiện tại, một điểm Fit số học thật thường chưa khả thi.

### 3.5.2. Giải thích kết quả

Khi có trung bình hợp lệ của cohort cho đủ bốn yếu tố, đóng góp được tính:

**Contrib_f = w_f × (score_f − mean_f) (3.12)**

Contrib dương biểu thị điểm của KOC cao hơn trung bình nhóm ở yếu tố đó; giá trị âm biểu thị thấp hơn. Đây là phân tích số học theo công thức, không phải SHAP. Backend có helper tính toán khi được cấp means; giao diện có khung hiển thị nhưng không tạo baseline giả. Hiện runtime chưa cung cấp đủ vector trung bình AF/PP/CES/PF cùng lúc nên đóng góp live chưa có giá trị. Khi thiếu, panel nêu điều kiện thay vì hiển thị 0.

Các giải thích khác gồm caption/URL được E5 đối chiếu, số bài và ngày quan sát, model version, cửa sổ dữ liệu, `history_fallback`, số bài đủ ER/AF, lý do thiếu điểm và tỷ trọng phí. Nhờ vậy người dùng phân biệt được bằng chứng với đầu ra mô hình.

### 3.5.3. Thuật toán xếp hạng

Luồng web hiện hành:

1. Đọc brief, mục tiêu, nền tảng, ngành và điều kiện lọc.
2. Lấy candidate trong phạm vi doanh nghiệp; loại hồ sơ không phù hợp vai trò và hồ sơ không có bài đăng gốc để so brief.
3. Nếu có campaign budget và phí tham khảo, cảnh báo tỷ trọng trên 25%, loại khỏi gợi ý mặc định khi trên 40%; phí thiếu giữ trạng thái cần hỏi.
4. So brief với tối đa 20 bài có nguồn mỗi hồ sơ; lấy trung bình tối đa ba cosine cao nhất để xếp thứ tự liên quan và trả caption/URL bằng chứng.
5. Khi mở phân tích hồ sơ, tính AF/PP/CES theo dữ liệu có; chỉ nhận PF từ model ER đủ điều kiện. Tính Fit/Contrib khi đủ toàn bộ thành phần và means cần thiết.
6. Trả phạm vi dữ liệu, ngày đo, lý do thiếu và cho người dùng xác nhận shortlist/kịch bản.

Đây là hai tầng điểm khác nhau: thứ tự khám phá dùng semantic relevance E5; Fit là điểm tổng hợp theo mục tiêu khi đủ dữ liệu. Web không giả vờ rằng bước 4 đã xếp theo Fit. Thay Fit vào thứ tự mặc định chỉ phù hợp sau khi có PF/means và kiểm định outcome. Nhân viên Marketing vẫn là người quyết định shortlist.

### 3.5.4. Ví dụ minh họa công thức

Ví dụ sau chỉ kiểm tra số học, không đại diện KOC thật. Với AF=70; Sim=0,8; Cons=0,7; Sent=0,6 thì PP=73. Với Q=0,75; positive=0,6; negative=0,1; DR=0,1; Act=1 thì CES=83. Cho PF=70, mục tiêu Cân bằng cho:

**Fit = 0,30 × 70 + 0,25 × 73 + 0,25 × 83 + 0,20 × 70 = 74,0**

Nếu trung bình nhóm của AF, PP, CES, PF đều bằng 50 thì Contrib lần lượt là +6,00; +5,75; +8,25; +4,00 điểm. Các đầu vào này là giả định nhằm minh họa cách áp dụng công thức; không phải kết quả của profile hoặc chiến dịch đang lưu trên Supabase.

### 3.5.5. Hướng học xếp hạng

Khi có đủ nhãn relevance brief–KOC hoặc outcome hợp tác gắn nguồn, có thể thử LightGBM LambdaRank [19], mỗi brief là một query group. Cần gán nhãn thống nhất, tách train/test theo campaign/creator và so với BM25, E5, cùng công thức Fit bằng Precision@K, Recall@K và NDCG@K [20]. Chỉ cân nhắc phát hành model ranker nếu cải thiện trên holdout mới và có đủ mẫu. Tại thời điểm chốt tài liệu chưa có gold relevance độc lập; không báo metric Precision@K/NDCG@K của ranker như kết quả đã đo.

## 3.6. Tham số mô hình và thuật toán

**Bảng 3.7. Ví dụ tính ER4, AF thô và phân vị AF**

| Bài | View | Like | Comment | Share | Save | ER4 | Aᵥ | Xᵥ (10.000 follower) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 20.000 | 1.200 | 80 | 60 | 100 | 7,20% | 0,0770 | 2,00 |
| 2 | 8.000 | 400 | 30 | 10 | 20 | 5,75% | 0,0613 | 0,80 |
| 3 | 50.000 | 3.500 | 200 | 300 | 400 | 8,80% | 0,0960 | 5,00 |
| Trung vị | — | — | — | — | — | 7,20% | 0,0770 | 2,00 |

Từ bảng trên, AF_raw = 0,0770 × [1 + ln(1 + 2)] ≈ 0,1616. Nếu cohort minh họa có AF_raw = [0,0800; 0,1200; 0,1616; 0,1400; 0,2100], phân vị trung hạng của 0,1616 là 70. Bảng chỉ minh họa phép tính; cohort thật phải được tạo từ hồ sơ cùng ngành, nền tảng và bậc follower, đủ ngưỡng dữ liệu đã nêu.


**Bảng 3.8. Cấu hình các thành phần AI**

| Thành phần | Cấu hình | Mục đích và tình trạng |
|---|---|---|
| ViSoBERT ngành v4 | T4; seed 42; LR 3e-5; batch 16, accumulation 2; max length 128; AdamW; FP16; chọn epoch 7/9 | Fine-tune 19 ngành; đang phục vụ |
| ViSoBERT sentiment | T4; seed 42; LR 2e-5; batch 16, accumulation 2; max length 128; AdamW; FP16; chọn epoch 4/5 | Fine-tune UIT-VSFC; pilot, chưa đánh giá gold KOC |
| TF-IDF baseline | `char_wb` n-gram 3–5; tối đa 50.000 feature; sublinear TF; Logistic Regression balanced, seed 42 | Baseline category |
| multilingual-E5-small | Encoder đóng băng; query/passage prefix; L2 normalize; top-3 bài | Retrieval brief–caption; chưa phải ranker outcome |
| CatBoost viral momentum [25] | Tesla T4; depth 6; 168 iterations; learning rate 0,05; L2 3; seed 42 | Pilot xếp hạng thay đổi log-view 18–30 giờ trên ViTIED [24] |
| Fit | Trọng số cố định theo Bảng 3.6; không tự train riêng | Tính được khi AF/PP/CES/PF hợp lệ |
| PF forecast ER | Horizon bảy ngày, split theo thời gian và baseline lịch sử | Chưa có model đủ điều kiện live |

**Bảng 3.9. Tham số và chính sách dữ liệu**

| Tham số | Giá trị/định nghĩa | Ghi chú |
|---|---|---|
| Dataset category active | 495 caption/329 tài khoản/19 ngành; 435/32/28 | Tách theo creator; holdout phát triển nhỏ |
| Metric window | 90 ngày, tối đa 20 bài mới nhất | Khi dưới 10 mẫu gần đây, fallback lịch sử có nhãn |
| AF cohort tối thiểu | 2 hồ sơ có dữ liệu | Ngưỡng tính, không đảm bảo tin cậy thống kê |
| Follower tiers | <10K; 10K–<100K; 100K–<500K; ≥500K | Dùng để tạo cohort AF/Q |
| Trần reach tương đối | (X_v\leq10) | Theo công thức AF |
| Fee warning/exclusion | >25% cảnh báo; >40% loại khỏi gợi ý mặc định | Chỉ khi có campaign budget và phí tham khảo |
| Fit version | `srs-0.1-2026-10-19` | Weights là khởi tạo, chưa calibrated |
| E5 query aggregation | Mean of top-3 cosine theo bài có nguồn | Không trung bình embedding toàn bộ caption |

## 3.7. Phương án đánh giá và kết quả hiện có

Không gộp accuracy phân loại, ranking relevance, coverage dữ liệu và số ca kiểm thử phần mềm thành một chỉ số. Mỗi tác vụ có đơn vị đánh giá riêng.

**Bảng 3.10. Độ đo và kết quả theo tác vụ**

| Tác vụ | Độ đo/đối chứng | Kết quả hiện có | Cách diễn giải |
|---|---|---|---|
| Phân loại 19 ngành | Accuracy, Macro-F1; TF-IDF/LR và E5 frozen LR | ViSoBERT v4: val Macro-F1 82,81%; test Accuracy 85,71%, Macro-F1 80,35% (24/28). TF-IDF v4: test Macro-F1 71,40%; E5 val Macro-F1 70,88% | Holdout chỉ 28 mẫu và dùng qua nhiều vòng phát triển; chưa đại diện deployment-wide accuracy |
| Sentiment UIT-VSFC | Accuracy, Macro-F1 | Val Macro-F1 86,13%; test Accuracy 93,65%, Macro-F1 82,85% trên 3.166 câu test | Không phải metric trên bình luận KOC |
| E5 brief–KOC | Precision@K, Recall@K, NDCG@K cần gold relevance | Chưa có relevance gold độc lập | Chỉ báo QA luồng/bằng chứng, không báo độ chính xác xếp hạng |
| CatBoost tăng view sớm | Top-quintile precision/recall; MAE, RMSE, R²; baseline ER/view/median | Validation P/R 0,551/0,551; streaming P/R 0,847/0,427, MAE 0,1369 log-growth, R² −0,076 | Pilot, prevalence test 39,93% khác validation; MAE validation 0,1023 kém median baseline 0,0985 |
| Coverage KOC | Hồ sơ/bài đủ điều kiện theo timestamp/nguồn | 366 profile có ER tham chiếu; 26/366 có ≥10 bài hợp lệ trong 90 ngày; phí xác nhận 0/366 | Không thể dùng để khẳng định mọi KOC có metric mới hoặc đủ forecast |

Model category v6 có validation Macro-F1 87,37% nhưng test Accuracy 78,57% và Macro-F1 72,28%, thấp hơn v4. Vì vậy v4 tiếp tục được phục vụ. ViSoBERT v4 có test accuracy Wilson 95% khoảng 68,51%–94,30%; đây là khoảng bất định của Accuracy với n=28, không phải khoảng Macro-F1 hoặc độ tin cậy dự báo.

CatBoost được train từ 3.762 cặp train/validation và 293 cặp streaming test, không trùng video ID. Pilot chỉ xếp hạng tăng trưởng view sớm giữa hai snapshot. Trên QA shortlist Supabase, 0/5 KOC có đủ input viral; điều này chứng minh kiểm tra điều kiện/coverage, không phải accuracy trên danh bạ sản phẩm.

## 3.8. Kết luận chương

Giải pháp ghép KOC của KOC.AI kết hợp truy hồi E5 theo brief, bộ chỉ số quan sát ER/AF, phân tích PP/CES trên mẫu, điều kiện PF, công thức Fit, ràng buộc ngân sách và giải thích bằng dữ liệu có nguồn. ViSoBERT v4 hỗ trợ phân loại 19 ngành; ViSoBERT sentiment được đánh giá trên UIT-VSFC; CatBoost GPU là pilot xếp hạng đà tăng view rất sớm. Các model và thuật toán có vai trò khác nhau, không thay thế lẫn nhau.

Web đã tích hợp luồng khám phá, phân tích hồ sơ, gợi ý shortlist, cảnh báo chi phí và kịch bản. Khi dữ liệu không đủ cho PF/Fit hoặc Contrib, kết quả giữ null và giải thích phạm vi thiếu. Hướng phát triển tiếp theo là thu thập outcome đúng kỳ có nguồn, xây dựng gold relevance KOC, đánh giá theo creator/thời gian và chỉ sau đó hiệu chỉnh/đào tạo ranker hoặc ER forecast.

## Tài liệu tham khảo bổ sung cho Chương 3

Các mục [1]–[20] hiện có của báo cáo giữ nguyên; các nguồn bổ sung dưới đây cần nhập vào danh mục chung và đánh lại số nếu thứ tự toàn văn khác.

[21] N. Nguyen, T. Phan, D.-V. Nguyen, K. Nguyen, “ViSoBERT: A Pre-Trained Language Model for Vietnamese Social Media Text Processing,” EMNLP, 2023. https://aclanthology.org/2023.emnlp-main.315/

[22] K. V. Nguyen et al., “UIT-VSFC: Vietnamese Students’ Feedback Corpus for Sentiment Analysis,” KSE, 2018. https://ieeexplore.ieee.org/document/8573337

[23] scikit-learn 1.6, “LogisticRegression” và “TfidfVectorizer.” https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html ; https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html

[24] M. N. Ho et al., “ViTIED: A Vietnamese TikTok Influencer Engagement Dataset and Big Data-Driven Predictive Framework,” RIVF, 2025. https://ieeexplore.ieee.org/abstract/document/11365168

[25] L. Prokhorenkova et al., “CatBoost: unbiased boosting with categorical features,” NeurIPS, 2018. https://proceedings.neurips.cc/paper_files/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html

[26] Cục Thông tin điện tử và Chuyển đổi số, “Bộ dữ liệu KOLs, MCN và Influencers.” https://kol.gov.vn/data/kol
