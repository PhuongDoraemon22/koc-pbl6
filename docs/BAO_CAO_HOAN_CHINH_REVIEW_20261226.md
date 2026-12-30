# Rà soát báo cáo KOC.AI bản hoàn chỉnh (1)

**Tệp được rà soát ban đầu:** `Bao_cao_KOC_AI_PBL6_hoan_chinh (1).docx`
**Ngày rà soát:** 26/12/2026
**Phạm vi:** nội dung báo cáo, đối chiếu bảng AI và dữ liệu với tài liệu trong `docs/`; không chỉnh trực tiếp tệp Word.

## Cập nhật sau khi rà bản có ảnh minh họa

Đã rà thêm tệp `D:\Downloads\Bao_cao_KOC_AI_PBL6_anh_minh_hoa.docx` (26/12/2026, 23:38). Bản mới có ảnh minh họa và đã sửa đúng trích dẫn ở Bảng 7.7; **không áp dụng lại góp ý sửa ba citation của Bảng 7.7 ở phần dưới**. Các caption Hình 7.5, 7.6, 7.7, 7.13 và 7.15 đã ghi dữ liệu giả định. Hai ghi chú ở mục 7.6.1 cũng nói rõ những hình nào là ảnh dựng và những hình nào dùng dữ liệu kiểm thử tạm; nên giữ để tránh người đọc hiểu nhầm ảnh minh họa là kết quả thực nghiệm.

Các điểm vẫn cần xử lý trong bản có ảnh:

- Bảng 2.2 vẫn còn `[Họ và tên SV1]`–`[Họ và tên SV4]` và `[…]%`.
- Cuối mục 7.6.5 vẫn còn dòng `[Bổ sung ảnh chụp: ...]` (đoạn Word 831). Chèn đủ ảnh được yêu cầu, đánh số tiếp từ Hình 7.17 và thêm caption/nguồn; hoặc xóa hẳn dòng hướng dẫn này nếu không bổ sung ảnh. Không để nguyên trong bản nộp.
- Tên mục 7.6.5 “Kết quả kiểm tra chức năng AI trên dữ liệu thật” hơi rộng so với nội dung có chiến dịch demo và kiểm thử trên dữ liệu cô lập. Có thể đổi thành “Kết quả kiểm tra chức năng AI và độ phủ dữ liệu” để tránh khẳng định mọi phép kiểm đều dùng dữ liệu vận hành.
- Bảng 7.8 vẫn để trống Test Accuracy của TF-IDF; cần xác nhận con số 75,00% cùng snapshot rồi mới điền.
- Các nhận xét về bằng chứng 792 ca, trạng thái AT ở Bảng 8.3, dữ liệu khán giả, split/baseline và mốc snapshot ở phần dưới vẫn áp dụng.

## Nhận xét chung

Báo cáo đã mô tả khá đầy đủ các nhóm phương pháp: ViSoBERT phân loại ngành và cảm xúc, multilingual-E5 truy hồi KOC, CatBoost xếp hạng đà tăng lượt xem, công thức AF/PP/CES/PF/Fit, tối ưu đội hình và Qwen tạo bản nháp. Phần thực nghiệm cũng có quy trình GPU, các baseline cho phân loại ngành và pilot CatBoost, đồng thời nêu rõ nhiều giới hạn dữ liệu. Đây là nền tốt để đáp ứng yêu cầu về thuật toán, thực nghiệm và so sánh.

Tuy nhiên, bản này **chưa nên xem là bản nộp cuối**. Có placeholder chưa điền, một số trích dẫn trong bảng sai số, một kết quả baseline bị bỏ trống dù tài liệu thí nghiệm có số liệu, và một số tuyên bố cần artefact kiểm thử để người đọc kiểm chứng. Các đề xuất dưới đây phân biệt lỗi xác định được với việc cần nhóm xác nhận; không tự điền tên, ảnh hoặc số liệu chưa có bằng chứng.

## A. Cần sửa trước khi nộp

### A1. Xóa các placeholder và hoàn thiện thông tin nhóm

| Vị trí | Vấn đề | Cách sửa |
|---|---|---|
| Chương 2, Bảng phân công (bảng trong Word số 10) | Còn `[Họ và tên SV1]` đến `[Họ và tên SV4]`, các ô `[…]%` | Điền tên, phần việc và tỷ lệ do nhóm xác nhận. Nếu không dùng tỷ lệ hoàn thành, bỏ cột phần trăm thay vì để placeholder. |
| Chương 7, đoạn ngay sau Bảng 7.13 (đoạn Word 831 ở bản có ảnh minh họa) | Còn nguyên `[Bổ sung ảnh chụp: ...]` | Chèn các ảnh còn thiếu và chú thích trạng thái dữ liệu; hoặc xóa dòng placeholder nếu không bổ sung. Không để câu hướng dẫn biên tập trong bản nộp. |
| Chương 7, mục 7.6.1 | Hình 7.4–7.16 chủ yếu là ảnh chụp dữ liệu kiểm thử tạm; năm hình được ghi riêng là ảnh dựng với dữ liệu giả định | Bản mới đã thêm ghi chú phân biệt này. Giữ chú thích, và cập nhật ảnh nào còn cũ so với giao diện AI hiện tại. Không trình bày dữ liệu minh họa như kết quả thực nghiệm. |

### A2. Kiểm tra lần cuối trích dẫn Bảng 7.7

Ở bản có ảnh minh họa, Bảng 7.7 đã dẫn đúng multilingual-E5 `[16]`, ViSoBERT `[22]` và CatBoost `[26]`. Góp ý sai số trong bản rà soát trước đã được giải quyết; không cần sửa lại ba mục này. Chỉ cần quét toàn báo cáo để kiểm tra các citation còn lại khớp danh mục cuối.

### A3. Điền Test Accuracy của TF-IDF ở Bảng 7.8

Bảng 7.8 (bảng Word số 57) đang để `–` ở **Test Accuracy** của TF-IDF + Logistic Regression. `docs/AI_EXPERIMENT_REPORT.md` ghi kết quả cùng snapshot v4 là **75,00%** accuracy và **71,40%** Macro-F1 trên test. Nếu đây đúng là artefact/nhánh baseline được dùng trong báo cáo, điền `75,00%` và dẫn nguồn artefact; nếu không cùng lần chạy, giữ dấu gạch ngang và ghi rõ lý do. Không để người đọc hiểu là không có phép đo trong khi tài liệu thí nghiệm có số.

### A4. Gắn bằng chứng cho kết quả 792 ca hồi quy

Tóm tắt, mục 7.6.5, Chương 8 và Chương 9 đều nhắc **792 đạt, 0 lỗi**. Trong `test-results/` hiện thấy XML cho các đợt ngày 16, 20 và 25/12, nhưng chưa thấy artefact tương ứng cho con số 792 ngày 26/12. Việc không thấy XML không chứng minh lượt chạy không diễn ra; nó có nghĩa là người đọc chưa có tệp để kiểm tra lại.

- Đính kèm hoặc dẫn tới log/XML/JUnit của đúng lượt chạy 26/12, kèm lệnh chạy, commit hoặc trạng thái mã, môi trường và thời điểm.
- Nếu con số 792 được tổng hợp từ nhiều suite, nêu rõ các suite, số test được bỏ qua và cách cộng tổng.
- Nếu không còn artefact, ghi số này là kết quả được nhóm ghi nhận nhưng **chưa lưu được báo cáo máy**; không gộp nó với 529 ca của ngày 25/12.
- Giữ câu phân biệt: đây là số ca phần mềm, không phải accuracy của AI.

### A5. Đối chiếu kết quả nghiệm thu với Bảng 8.3

Bảng 8.3 không cho thấy toàn bộ test case SRS đều đạt: AT-01 một phần; AT-04 một phần; AT-05 một phần; AT-09 chưa kiểm; AT-11 một phần; AT-12 chưa đáp ứng; AT-13 một phần. Nên thêm một câu tổng kết ngay sau bảng và giữ cách diễn đạt kết luận phù hợp: **đã kiểm tra một phần luồng nghiệm thu; còn các ca nêu trên**, thay vì để con số regression 792 bị hiểu thành mọi yêu cầu SRS đã đạt.

AT-05 còn có khác biệt nghiệp vụ cụ thể: SRS SLA-07 cho phép Quản trị chọn Quản lý làm người duyệt cấp cao thay, trong khi phần mô tả mã hiện tại chỉ cho ủy quyền cùng vai trò và yêu cầu Quản trị doanh nghiệp ở bước duyệt cấp cao. Chốt một nguồn chuẩn (SRS hoặc code), sửa bên còn lại và cập nhật kết quả AT-05. Bản báo cáo hiện đã nêu phát hiện ở đoạn Word 861; cần đưa trạng thái giải quyết vào kết luận kiểm thử.

### A6. Không ghi “Đã có” nếu đó chỉ là trường dữ liệu

Ở Chương 4, yêu cầu KOC-01 ghi hồ sơ có thông tin khán giả và trạng thái “Đã có”. Bảng độ phủ dữ liệu 7.4 chưa có dòng về dữ liệu nhân khẩu học khán giả; đối chiếu Supabase được ghi trong bàn giao dự án là hiện **0/366 hồ sơ có số liệu khán giả được xác minh**. Hãy phân biệt:

- trường/schema hoặc màn hình đã triển khai;
- số hồ sơ thực sự có dữ liệu, nguồn và ngày đo.

Đề nghị sửa trạng thái KOC-01 thành “Có trường/thành phần giao diện; dữ liệu hiện có 0/366” hoặc “Một phần”, đồng thời thêm dòng coverage tương ứng ở Bảng 7.4. Không suy ra giới tính, tuổi, khu vực hay sở thích từ caption/follower.

## B. Cần bổ sung để phần AI đáp ứng chặt yêu cầu đồ án

### B1. Bổ sung baseline cho phân tích cảm xúc hoặc giới hạn kết luận rõ hơn

Đoạn 7.3.1 (Word 727) đã thừa nhận sentiment chưa có so sánh baseline. Đây là thiếu sót dễ thấy vì yêu cầu đồ án có thực nghiệm và so sánh mô hình. Tốt nhất chạy baseline trên **đúng split UIT-VSFC 11.425/1.583/3.166**, cùng cách loại trùng và cùng seed, chẳng hạn TF-IDF + Logistic Regression và majority-class baseline; báo Accuracy, Macro-F1, F1/precision/recall từng lớp, confusion matrix và support. Chỉ thêm số sau khi có log/artifact.

Nếu không kịp chạy, giữ câu nói rõ “chưa có so sánh baseline”, và tránh diễn đạt kết quả 82,85% như bằng chứng mô hình tốt hơn phương pháp khác. Nêu đây là đánh giá ngoài miền KOC, trên corpus phản hồi sinh viên; báo cáo đã nói điều này đúng ở mục 7.5.2 và nên giữ nguyên.

### B2. Bổ sung benchmark cho ghép KOC, hoặc giữ đây là phần chưa định lượng

Mục 7.5.4 mô tả đúng rằng E5 là điểm tương đồng, không phải xác suất thành công; hiện chưa có nhãn liên quan brief–KOC, Precision@K hay NDCG@K. Đây là một giới hạn trọng yếu của chức năng ghép KOC.

Để tuyên bố chất lượng gợi ý, cần tạo một bộ brief tiếng Việt có KOC liên quan được đánh giá độc lập (ít nhất hai người gán nhãn và giải quyết bất đồng), sau đó so E5 với BM25 trên cùng truy vấn và cùng tập KOC. Báo cáo Precision@K, Recall@K, NDCG@K, số brief, số nhãn, quy tắc lấy mẫu và độ đồng thuận. Nếu chưa có tập đó, giữ kết luận ở mức **đã tích hợp truy hồi có bằng chứng, chưa đo chất lượng ranking**, và nhắc hạn chế này cả trong tóm tắt/kết luận.

### B3. Hoàn thiện đối chứng của pilot CatBoost

Bảng 7.10 so CatBoost với cách xếp theo ER/view ở test; baseline dự đoán median chỉ xuất hiện ở validation. Tài liệu thí nghiệm cho biết median MAE validation là 0,0985 và CatBoost MAE validation 0,1023. Để kết luận về regression test, thêm số median baseline trên test từ artefact chạy gốc nếu còn; nếu không còn, xóa hoặc hạ mức câu khẳng định rằng CatBoost kém median trên test. Giữ các cảnh báo đã nêu đúng: test có base rate top-quintile 39,93% khác validation 20,07%, test R² âm và pilot không dự báo lượt xem cuối/đơn/doanh thu/ROAS/viral.

Ở phần tái lập, ghi rõ số cặp train/validation/test và số creator từng tập, tiêu chí gắn nhãn top-quintile, feature timestamp và quy tắc tách. Không viết “creator-disjoint test” nếu chỉ xác nhận được video ID không chồng lặp.

### B4. Làm rõ Fit và nguồn học thuật

Phần công thức Fit và trọng số theo mục tiêu là điểm mạnh, nhưng trọng số được ghi là khởi tạo theo đặc tả, chưa hiệu chỉnh bằng dữ liệu. Giữ rõ đây là **công thức hỗ trợ quyết định**, không phải mô hình ML đã được huấn luyện hoặc một điểm đã chứng minh dự báo thành công. Chỗ thiếu PF thì để Fit trống, không chuẩn hóa lại tổng trọng số.

Danh mục [3] hiện là SRS v1.0, còn Bảng 3.20 ghi `srs-0.1-2026-10-19` làm phiên bản Fit. Thêm mục riêng cho tài liệu `SRS KOC.AI Studio v0.1.docx`, nêu ngày/phiên bản chính xác; phân biệt tài liệu nền với SRS 1.0. Bổ sung bài báo gốc Huynh và cộng sự (2022), DOI `10.1371/journal.pone.0274596`, rồi mô tả ngắn AF, passion point và content creation score nào được kế thừa, điều chỉnh hoặc bổ sung trong công thức KOC.AI. Không gán Fit hoặc CES cho bài báo nếu cách định nghĩa trong code khác bài báo.

### B5. Chốt mốc dữ liệu và kiểm tra phép cộng coverage

Bảng 7.4 ghi ngày snapshot 26/12 nhưng thiếu giờ chốt và phiên bản truy vấn. Ghi mốc `as of` có múi giờ, cách đếm nguồn và phiên bản schema/migration. Tài liệu coverage trong `docs/reports/ai/koc_data_coverage_20261226.md` mô tả các lô 8 + 415 + 7 quan sát nhưng kết luận 431; các số được nêu cộng thành 430. Cần đối chiếu log import/Supabase để xác định có một lô hoặc bản ghi khác chưa được kể hay tổng phải sửa.

Có quan sát công khai mới được nhập sau thời điểm lưu bản Word; trước khi chốt Bảng 7.4, chạy lại query thống kê một lần và thống nhất số snapshot giữa báo cáo chính, `docs/AI_EXPERIMENT_REPORT.md` và coverage report. Không cộng đơn giản số observation mới vào 934 nếu metric chỉ lấy tối đa 20 bài/hồ sơ hoặc nếu các quan sát nằm ngoài cửa sổ đo.

## C. Tài liệu tham khảo và trích dẫn

### C1. Dùng nguồn gốc và liên kết ổn định

Các mục [4]–[6] hiện dẫn qua nguồn tổng hợp/thứ cấp. Nên thay bằng hồ sơ văn bản chính thức trên Cổng văn bản Chính phủ:

- [Luật 75/2025/QH15 sửa đổi Luật Quảng cáo](https://vanban.chinhphu.vn/?classid=1&docid=214561&pageid=27160)
- [Nghị định 87/2026/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=217695&pageid=27160&typegroupid=4)
- [Luật 91/2025/QH15 về Bảo vệ dữ liệu cá nhân](https://vanban.chinhphu.vn/?classid=1&docid=214590&pageid=27160)

Ghi cơ quan ban hành, số văn bản, ngày ban hành/ngày hiệu lực khi nội dung báo cáo cần đến các mốc này, cùng ngày truy cập.

### C2. Hoàn thiện các mục thiếu DOI/URL/ngày truy cập

Danh mục hiện có một số tài liệu học thuật chỉ ghi tên hội nghị/tạp chí, chưa có liên kết để truy ngược. Bổ sung đường dẫn chính thức/DOI cho [11], [20], [23]–[26]; ghi ngày truy cập và revision/model card cho [27]. Mục [23] PhoBERT có trang ACL Anthology; [20] Sentence-BERT cũng có trang ACL; [24] LightGBM có trang proceedings NeurIPS; [25] NDCG có DOI `10.1145/582415.582418`; [26] CatBoost có proceedings NeurIPS. Cần thống nhất tên hội nghị, năm, số trang, tác giả và cách viết DOI.

Mục 3.8/7.4.4 có nói Qwen chạy qua `llama.cpp`, nhưng danh mục chỉ dẫn Qwen. Thêm nguồn chính thức cho `llama.cpp` và ghi rõ phiên bản/commit runtime nếu con số latency hoặc môi trường chạy phụ thuộc vào nó.

### C3. Nêu điều kiện sử dụng ViSoBERT

Bài ViSoBERT trong ACL Anthology ghi model được cung cấp **chỉ cho mục đích nghiên cứu**. Vì báo cáo đặt model vào một ứng dụng marketing, thêm một ghi chú giới hạn: kết quả thuộc nguyên mẫu/học thuật; trước triển khai thương mại hoặc phân phối rộng phải kiểm tra và đáp ứng điều kiện sử dụng model/dữ liệu. Không chỉ dựa vào giấy phép mã nguồn để kết luận quyền sử dụng trọng số.

## D. Điểm đang làm tốt, nên giữ

- Phân biệt đúng ViSoBERT v4 đang phục vụ với v6 chỉ là thí nghiệm; không chọn v6 chỉ vì validation cao hơn.
- Báo cáo Macro-F1 cùng Accuracy cho phân loại ngành, nói rõ test chỉ có 28 mẫu và khoảng Wilson chỉ áp dụng cho Accuracy.
- Tách đúng sentiment UIT-VSFC khỏi đánh giá bình luận KOC; không nhận 82,85% là độ chính xác trên miền KOC.
- Gọi CatBoost là pilot tăng trưởng lượt xem sớm; không đổi tên thành dự báo viral/hiệu quả chiến dịch.
- Trình bày E5 score là độ tương đồng, ghi thiếu nhãn relevance và chưa có Precision@K/NDCG@K.
- Giữ nguyên nguyên tắc Fit null khi thiếu yếu tố, không suy diễn phí, doanh thu, đơn hàng, ROAS hoặc dữ liệu nhân khẩu học.
- Phần giới hạn Chương 9 tương đối thẳng thắn; cần bảo đảm phần tóm tắt/kết luận không nói mạnh hơn các giới hạn này.

## Checklist hoàn tất bản báo cáo

- [x ] Điền thông tin thành viên và bỏ toàn bộ placeholder.
- [ x] Cập nhật ảnh Chương 7; gắn nhãn dữ liệu demo/kiểm thử đúng thực tế.
- [ ] Giữ citation đã sửa ở Bảng 7.7; quét lại toàn báo cáo để kiểm tra các citation còn lại.
- [ ] Xác nhận/điền Test Accuracy TF-IDF trong Bảng 7.8.
- [ ] Đính kèm artefact hoặc hạ mức khẳng định về 792 ca; phân biệt đợt 25/12 và 26/12.
- [ ] Tổng kết trạng thái AT-01–14 và xử lý khác biệt AT-05/SLA-07.
- [ ] Sửa trạng thái dữ liệu khán giả KOC-01; thêm coverage 0/366 nếu snapshot vẫn đúng.
- [ ] Bổ sung baseline sentiment và CatBoost test-median nếu artefact cho phép; nếu không, ghi rõ chưa có.
- [ ] Giữ giới hạn cho gợi ý E5 hoặc bổ sung benchmark relevance có nhãn.
- [ ] Thêm SRS v0.1, nguồn Huynh et al. và nguồn `llama.cpp`; hoàn thiện DOI/URL/access date.
- [ ] Chốt mốc snapshot và reconcile phép cộng 431 observations trong tài liệu coverage.
- [ ] Đọc lại tóm tắt, kết luận và hướng phát triển để các tuyên bố nhất quán với bảng số liệu và các ca chưa đạt.

## Nguồn đối chiếu

- Báo cáo chính: `Bao_cao_KOC_AI_PBL6_hoan_chinh (1).docx`.
- `docs/AI_EXPERIMENT_REPORT.md` — cấu hình, snapshot và số liệu so sánh AI.
- `docs/reports/ai/viral_momentum_pilot_20261226.md` — dữ liệu, split và giới hạn CatBoost.
- `docs/reports/ai/koc_data_coverage_20261226.md` — coverage KOC và lịch sử nhập observations.
- `docs/AI_CHAPTER3_IMPLEMENTATION_AUDIT_20261226.md` — đối chiếu chương 3 với triển khai.
- Nguồn học thuật/chuẩn: [ViSoBERT ACL Anthology](https://aclanthology.org/2023.emnlp-main.315/), [Huynh et al. 2022, PLOS ONE](https://doi.org/10.1371/journal.pone.0274596), [PhoBERT ACL Anthology](https://aclanthology.org/2020.findings-emnlp.92/), [Sentence-BERT ACL Anthology](https://aclanthology.org/D19-1410/), [LightGBM NeurIPS](https://papers.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html).
