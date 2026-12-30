# KOC.AI — AI tiếng Việt, dữ liệu 19 ngành và thực nghiệm Colab GPU

Cập nhật 26/12/2026. Web phục vụ ViSoBERT ngành v4 và ViSoBERT cảm xúc; CatBoost pilot xếp hạng đà tăng lượt xem sớm đã được đăng ký và nối vào UI. Snapshot mới, model đã train và model đang phục vụ có vòng đời riêng. Đây là pilot, chưa nghiệm thu toàn bộ SRS; mobile do thành viên khác phụ trách.

## 1. Thuật toán và mô hình đề xuất

| Bài toán | Phương pháp | Trạng thái |
| --- | --- | --- |
| Phân loại 19 ngành | ViSoBERT [1,6], fine-tune toàn bộ trọng số trên T4 | v4 active; phân tích nội dung và gợi ý ngành brief |
| Cảm xúc | ViSoBERT fine-tune UIT-VSFC [3,8] trên T4 | Active pilot; chưa có gold bình luận KOC |
| Ghép KOC | Multilingual E5 cố định [2,7] + cosine từng bài có nguồn | Có truy hồi/giải thích; chưa ranker học outcome |
| Đội hình chiến dịch | Tối ưu rời rạc theo phí có nguồn + heuristic đa dạng | Shortlist → hỏi giá → phương án sửa/lưu; không tự duyệt |
| Viết caption/kịch bản | Qwen3-4B-Instruct-2507 [9], GGUF Q4_K_M [10], llama.cpp [11] CPU | Pretrained; dự án chưa fine-tune LLM |
| Intent/risk/kiểm nội dung | Luật NLP/brand + ngành/cảm xúc + bằng chứng | Chưa có gold độc lập cho intent/fraud |
| Tóm tắt hồ sơ/kết quả | Template trên dữ liệu được cấp quyền | Có nguồn; con người quyết định |
| Xếp hạng đà tăng view sớm | CatBoost GPU trên snapshot nghiên cứu ViTIED | Pilot active; chỉ xếp hạng 18–30h nếu đủ dữ liệu, chưa calibrated |
| Forecast ER/views cuối/PF/đơn/doanh thu/ROAS | Hợp đồng dữ liệu, baseline và kiểm điều kiện | Chưa đủ outcome campaign đúng kỳ để train/nghiệm thu |

ViSoBERT [1] biểu diễn caption bằng XLM-RoBERTa với đầu phân loại K lớp. Dự án fine-tune cả encoder và đầu phân loại, không đề xuất kiến trúc ngôn ngữ mới. Weighted cross-entropy dùng w_c=sqrt(N/(K·n_c)), N và n_c chỉ lấy train; loss batch=−Σ_i w_yi·log p(y_i|x_i)/Σ_i w_yi. AdamW, warmup tuyến tính, gradient accumulation, FP16; checkpoint chọn bằng Macro-F1 validation.

E5 [2,7] giữ encoder cố định, prefix query/passage theo runtime và chuẩn hóa L2. Điểm liên quan là trung bình tối đa ba cosine cao nhất giữa brief và caption có nguồn của một KOC. Utility dùng để sắp xếp/tối ưu, không là xác suất Fit, thành công hoặc unique reach. Hồ sơ tự mô tả rõ xưởng/tổng kho/nhà xuất bản bị loại khỏi gợi ý mặc định để rà vai trò; không suy diễn quốc tịch hoặc quyền tài khoản.

Đội hình có giá: tối đa Σ_i u_i·x_i, x_i∈{0,1}, với Σ_i f_i·x_i≤B, số KOC trong giới hạn, tỷ trọng phí từng KOC và ngành bắt buộc. Dynamic programming lưu (số lượng, đơn vị chi phí, bitmask ngành); phí làm tròn lên, ngân sách làm tròn xuống theo bước rời rạc để tránh vượt trần. Tối ưu chỉ trên lưới chi phí này. Phương án bổ sung dùng heuristic nội dung/cơ cấu/chi phí, không được gọi là ba nghiệm tối ưu.

Thiếu giá vẫn có thể gợi ý shortlist/hỏi giá; tổng phí/phần dư là null nếu có giá chưa biết. Tối đa ba nhóm khác nhau, không tạo nhóm trùng để đủ số lượng. KOC nhỏ không đồng nghĩa phí thấp. Kịch bản là bản nháp sửa được; ngân sách là giới hạn nhập, không phải chi phí chốt hoặc forecast.

## 2. Dữ liệu Việt Nam và làm giàu nguồn

| Snapshot | Caption | Tài khoản | Train / validation / test | Trạng thái |
| --- | --- | --- | --- | --- |
| v2 | 469 | 308 | 409 / 32 / 28 | Đã train; không phục vụ |
| v3 | 481 | 320 | 421 / 32 / 28 | Đã train; không phục vụ |
| v4 | 495 | 329 | 435 / 32 / 28 | Đang phục vụ |
| v5 | 505 | 339 | 445 / 32 / 28 | Đã train; không phục vụ |
| v6 | 526 | 357 | 466 / 32 / 28 | Đã train; không phục vụ |

V1 lịch sử: 203 caption/179 tài khoản,143/32/28. Ngày 20/12 giữ 14 bài cho v4 và 10 cho v5. Ngày 25/12 giữ thêm 22 caption sau rà nguồn, hai lô lần lượt 12 và 10. V6 bỏ đúng một mẫu TRAIN cũ ngoài cửa sổ nguồn 365 ngày, không sửa ngày đăng hoặc holdout. 505+22−1=526 caption/357 tài khoản,466/32/28. Số bài mới không đồng nghĩa số KOC mới độc lập.

Audit nguồn ngày 25/12: 39 video tiếng Việt mới, không trùng ID V6, đang chờ rà nhãn; 0 mẫu được duyệt vào train. 31 đầu mối tìm nguồn khác chưa xác minh trang và chưa phải caption. Không cộng các mục này vào snapshot hoặc metric model. Chi tiết: docs/AI_DATA_ENRICHMENT_AUDIT_20261225.md.

| Ngành | Train V6 | Ứng viên mới chưa duyệt |
| --- | --- | --- |
| Chăm sóc cá nhân | 18 | 2 |
| Dành cho bé | 19 | 5 |
| Đồ chơi | 39 | 0 |
| Giày dép | 24 | 2 |
| May mặc | 17 | 1 |
| Mỹ phẩm | 16 | 3 |
| Nhà bếp | 24 | 3 |
| Nhà cửa | 21 | 3 |
| Phụ kiện | 22 | 4 |
| Phương tiện cơ giới | 14 | 2 |
| Quần áo nam | 31 | 5 |
| Quần áo trẻ em | 33 | 0 |
| Sức khỏe | 19 | 3 |
| Tạp hóa | 49 | 2 |
| Thể thao | 14 | 0 |
| Thiết bị điện tử | 16 | 0 |
| Thiết bị gia dụng | 50 | 2 |
| Thời trang nữ | 23 | 2 |
| Túi | 17 | 0 |

KOL.gov.vn [12] có CSV công khai thông tin kênh; file audit có 2.333 dòng, nhiều trường follower/view/like trống hoặc bằng 0 và không có ngày đo theo từng dòng. Không nhập vào dữ liệu sản phẩm hay dùng làm số hiện hành. ViTIED [13] được dùng riêng cho pilot ranker tăng trưởng view; không dùng cho snapshot 19 ngành.

Thu thập HTML TikTok công khai thông thường, không cookie đăng nhập, vượt challenge hoặc mở lượt Apify trả phí mới. Ngày đăng và ngày đo riêng; giữ ID nguồn và hash. Preview → kiểm xung đột/tuổi nguồn → xác nhận nhập → rà nhãn → duyệt snapshot có audit. Loại nguồn bản tin/cửa hàng rõ ràng/nội dung không phù hợp/ít người theo dõi; vai trò hồ sơ công khai còn là rà soát, chưa xác minh trải nghiệm mua hàng.

Rà 505 mẫu nền: 49 mẫu bằng chứng ngôn ngữ yếu được đọc trực tiếp, 46 chủ yếu hashtag ít thông tin, 0 bị loại vì ngoài tiếng Việt. Có hashtag không dấu/từ mượn/thương hiệu; không dịch hoặc viết thêm caption. Một trợ lý rà theo ủy quyền, chưa gold độc lập/IAA; không xác minh quốc tịch hoặc consent riêng.

| Ngành | Train đang phục vụ | Validation | Test phát triển |
| --- | --- | --- | --- |
| Chăm sóc cá nhân | 15 | 1 | 2 |
| Dành cho bé | 19 | 1 | 2 |
| Giày dép | 22 | 2 | 2 |
| May mặc | 9 | 1 | 2 |
| Mỹ phẩm | 12 | 2 | 1 |
| Nhà bếp | 24 | 2 | 1 |
| Nhà cửa | 22 | 2 | 1 |
| Phương tiện cơ giới | 14 | 2 | 1 |
| Phụ kiện | 22 | 2 | 2 |
| Quần áo nam | 28 | 2 | 2 |
| Quần áo trẻ em | 33 | 1 | 1 |
| Sức khỏe | 14 | 2 | 1 |
| Thiết bị gia dụng | 50 | 2 | 1 |
| Thiết bị điện tử | 11 | 2 | 2 |
| Thể thao | 13 | 1 | 1 |
| Thời trang nữ | 22 | 2 | 2 |
| Túi | 17 | 1 | 2 |
| Tạp hóa | 49 | 2 | 1 |
| Đồ chơi | 39 | 2 | 1 |

### 2.1. Số liệu KOC trên web

Migration 028 nối danh mục/hồ sơ/corpus AI đến bộ đếm có nguồn: bản đo mới nhất mỗi bài, tối đa 20 bài mới nhất/90 ngày; bỏ demo, thời điểm tương lai/nguồn sai. ER công khai=trung vị 100·(likes+comments+shares)/views (ER3), khác ER4 của SRS có saves. Tổng bộ đếm chỉ cộng phần đã biết, kèm số bài có mỗi chỉ số; thiếu không tự điền 0. Khi áp dụng live,179/360 hồ sơ có ER nguồn so với trước đó ER danh mục đều trống; trang đầu có sáu điểm. Đây là phạm vi tại thời điểm kiểm, không bảo đảm mọi hồ sơ đủ dữ liệu. Phí thiếu không suy đoán từ followers.

## 3. Chia tập và đối chứng

Giữ nguyên 32 validation/28 test cùng creator/nội dung/nhãn từ v1 đến v6. Bổ sung chỉ train; chặn creator holdout, trùng chuẩn hóa NFC/che liên hệ, gần trùng character-4gram Jaccard≥0,85 với holdout và tối đa35 caption/creator. Không refit validation. Holdout dùng nhiều lần là benchmark phát triển, mỗi ngành1–2 test; chưa test độc lập mới hoặc temporal split FR-O04.

TF-IDF char_wb3–5,tối đa50.000 đặc trưng,sublinear TF [5]; LR class_weight=balanced,max_iter1000,seed42 [4], C chọn bằng validation. E5 small revision614241f622f53c4eeff9890bdc4f31cfecc418b3 giữ encoder cố định, trích đặc trưng trên T4 rồi fit LR CPU. Đây không phải fine-tune E5. Hai baseline cùng snapshot/split; ZIP chỉ xuất test của nhánh được chọn, không điền test nhánh còn thiếu.

## 4. Huấn luyện thật Google Colab T4

Model gốc uitnlp/visobert, revision 80164d176be1df83c1c6ded102ae222efa10d6fb [1,6]. Model card ghi AGPL-3.0/mục đích nghiên cứu. Colab kiểm hash/chữ ký/split và dừng nếu không CUDA. Chỉ upload mã/snapshot/chữ ký/public key có hạn một giờ; không Admin credentials/JWT/private key. Máy chủ kiểm nguồn live lại trước đăng ký/kích hoạt.

| Tham số | Ngành đang phục vụ | Cảm xúc |
| --- | --- | --- |
| seed | 42 | 42 |
| epochs_max | 10 | 5 |
| epochs_completed | 9 | 5 |
| learning_rate | 3e-05 | 2e-05 |
| batch_size | 16 | 16 |
| gradient_accumulation_steps | 2 | 2 |
| effective_batch_size | 32 | 32 |
| max_length | 128 | 128 |
| optimizer | AdamW | AdamW |
| weight_decay | 0.01 | 0.01 |
| warmup_ratio | 0.1 | 0.1 |
| gradient_clip_norm | 1.0 | 1.0 |
| mixed_precision | fp16 | fp16 |
| early_stopping_patience | 2 | 2 |

| Thí nghiệm GPU | GPU / Torch / CUDA | Epoch chọn / hoàn tất | Giây train |
| --- | --- | --- | --- |
| sentiment_gpu | Tesla T4 / 2.14.1+cu130 / 13.0 | 4 / 5 | 434.72 |
| category_visobert_v1 | Tesla T4 / 2.14.1+cu130 / 13.0 | 9 / 10 | 34.30 |
| category_visobert_v2 | Tesla T4 / 2.14.1+cu130 / 13.0 | 8 / 10 | 50.45 |
| category_visobert_v3 | Tesla T4 / 2.14.1+cu130 / 13.0 | 8 / 10 | 50.80 |
| category_visobert_v4 | Tesla T4 / 2.14.1+cu130 / 13.0 | 7 / 9 | 61.10 |
| category_visobert_v5 | Tesla T4 / 2.14.1+cu130 / 13.0 | 6 / 8 | 41.07 |
| category_visobert_v6 | Tesla T4 / 2.14.1+cu130 / 13.0 | 8 / 10 | 68.35 |

UIT-VSFC [3,8] sau bỏ một mẫu trùng còn16.174 câu, giữ split11.425/1.583/3.166. Miền phản hồi sinh viên khác bình luận KOC; accuracy không thay nghiệm thu miền đích và neutral còn yếu. Writer [9–11] là pretrained CPU, chưa được dự án fine-tune GPU.

## 5. Kết quả, so sánh và quyết định phục vụ

Accuracy=đúng/N; Precision_c=TP/(TP+FP), Recall_c=TP/(TP+FN), F1_c=2TP/(2TP+FP+FN); Macro-F1 trung bình mọi lớp, mẫu số0 cho điểm0. Generator tính lại Accuracy/Macro-F1/support từ confusion matrix của từng ZIP/report.

| Thí nghiệm | Macro-F1 val | Accuracy test | Macro-F1 test |
| --- | --- | --- | --- |
| sentiment_gpu | 86,13% | 93,65% | 82,85% |
| category_visobert_v1 | 52,81% | 60,71% | 50,53% |
| category_e5_v1 | 65,09% | 71,43% | 64,91% |
| category_visobert_v2 | 75,09% | 71,43% | 65,44% |
| category_tfidf_v2 | 74,39% | 78,57% | 78,42% |
| category_visobert_v3 | 76,14% | 85,71% | 77,02% |
| category_tfidf_v3 | 74,39% | 75,00% | 72,28% |
| category_visobert_v4 | 82,81% | 85,71% | 80,35% |
| category_tfidf_v4 | 77,02% | 75,00% | 71,40% |
| category_visobert_v5 | 77,89% | 78,57% | 74,04% |
| category_e5_v5 | 70,88% | 82,14% | 75,44% |
| category_visobert_v6 | 87,37% | 78,57% | 72,28% |
| category_tfidf_v6 | 77,72% | 75,00% | 71,58% |

| Baseline snapshot | TF-IDF val | Frozen E5 val | Nhánh xuất test |
| --- | --- | --- | --- |
| v1 | 63,51% | 65,09% | frozen_multilingual_e5_logistic_head |
| v2 | 74,39% | 70,88% | tfidf_char_logistic_regression |
| v3 | 74,39% | 70,88% | tfidf_char_logistic_regression |
| v4 | 77,02% | 70,88% | tfidf_char_logistic_regression |
| v5 | 70,00% | 70,88% | frozen_multilingual_e5_logistic_head |
| v6 | 77,72% | 70,53% | tfidf_char_logistic_regression |

Đang phục vụ v4: validation Macro-F1 82,81%, test Accuracy 85,71%, Macro-F1 80,35%. V4 được chọn bằng validation so v3/TF-IDF/E5 rồi kiểm CPU/nguồn trước kích hoạt. V5 thêm dữ liệu nhưng giảm điểm, không kích hoạt; mọi lần chạy được giữ, không tuyên bố dữ liệu tăng luôn làm model tốt hơn.

V6 chọn epoch 8 bằng validation Macro-F1 87,37%. Test Accuracy 78,57%, Macro-F1 72,28%: validation tăng nhưng test giảm. Giữ v4 phục vụ, v6 là thí nghiệm. Quyết định phát hành sau khi thấy test suy giảm là thận trọng hậu nghiệm, không là chọn model thuần validation hay phép kiểm độc lập. Cần holdout/gold mới, cross-validation theo KOC và nhiều seed trước kết luận cải thiện tổng quát.

Model phục vụ đúng 24/28; Wilson95% Accuracy 68,51%–94,30%, chỉ minh họa bất định tập nhỏ, không là khoảng Macro-F1 hoặc xác suất calibrated. Chưa nhiều seed hoặc kiểm ưu thế thống kê.

![Loss và Macro-F1 validation của model phục vụ; chọn epoch bằng validation.](reports/ai/category_19_v4_learning.png)

Loss và Macro-F1 validation của model phục vụ; chọn epoch bằng validation.

![Ma trận ngành:28 mẫu benchmark phát triển.](reports/ai/category_19_v4_confusion.png)

Ma trận ngành:28 mẫu benchmark phát triển.

| Ngành | Precision | Recall | F1 | Support |
| --- | --- | --- | --- | --- |
| Chăm sóc cá nhân | 100,00% | 100,00% | 100,00% | 2 |
| Dành cho bé | 100,00% | 100,00% | 100,00% | 2 |
| Giày dép | 66,67% | 100,00% | 80,00% | 2 |
| May mặc | 100,00% | 100,00% | 100,00% | 2 |
| Mỹ phẩm | 100,00% | 100,00% | 100,00% | 1 |
| Nhà bếp | 100,00% | 100,00% | 100,00% | 1 |
| Nhà cửa | 50,00% | 100,00% | 66,67% | 1 |
| Phương tiện cơ giới | 50,00% | 100,00% | 66,67% | 1 |
| Phụ kiện | 66,67% | 100,00% | 80,00% | 2 |
| Quần áo nam | 100,00% | 100,00% | 100,00% | 2 |
| Quần áo trẻ em | 100,00% | 100,00% | 100,00% | 1 |
| Sức khỏe | 100,00% | 100,00% | 100,00% | 1 |
| Thiết bị gia dụng | 100,00% | 100,00% | 100,00% | 1 |
| Thiết bị điện tử | 100,00% | 50,00% | 66,67% | 2 |
| Thể thao | 0,00% | 0,00% | 0,00% | 1 |
| Thời trang nữ | 100,00% | 100,00% | 100,00% | 2 |
| Túi | 100,00% | 50,00% | 66,67% | 2 |
| Tạp hóa | 100,00% | 100,00% | 100,00% | 1 |
| Đồ chơi | 0,00% | 0,00% | 0,00% | 1 |

![Cảm xúc UIT-VSFC; không thay benchmark KOC.](reports/ai/sentiment_gpu_confusion.png)

Cảm xúc UIT-VSFC; không thay benchmark KOC.

## 6. Luồng web đã kiểm thật

| Vai trò | Luồng |
| --- | --- |
| Marketing | Brief → ngành model gợi ý/tự xác nhận → KOC/bản đồ có nguồn → shortlist → sửa/lưu phương án → viết/sửa/kiểm/lưu nội dung → thương lượng/Actual/tóm tắt |
| Quản lý Marketing | Snapshot hồ sơ → tóm tắt/rủi ro/bằng chứng → người có quyền quyết định → theo dõi/yêu cầu train |
| Quản trị doanh nghiệp | Dữ liệu được cấp quyền → tóm tắt/kết quả/theo dõi trong doanh nghiệp |
| Admin | Nguồn → preview/rà nhập → nhãn/snapshot → Colab T4 → hash/runtime/nguồn → đăng ký và kích hoạt riêng; queue/ngưỡng |

Bản đồ trước danh mục, Enter mở hồ sơ, chuyển sang followers–ER khi thiếu cặp phí–ER và ghi rõ phạm vi trang/nhóm AI. Profile có tổng bộ đếm/số bài/ngày đo. Gợi ý ngành trả phiên bản model và nút tự áp dụng, không âm thầm thay bộ lọc. Dashboard chiến dịch mở ngay AI gợi ý nhóm, xác nhận shortlist, điền/sửa/lưu kịch bản mà không chế phí.

Ô nhập số dùng dấu chấm hàng nghìn/dấu phẩy thập phân; FormData gửi số chuẩn theo đúng đơn vị triệu/đồng. Chọn nhanh1/5/10/20/50/100 triệu kèm tiền tương đương; giữ min/max/step,số0,reset,lỗi nghiệp vụ. Không định dạng tiền cho điện thoại/CCCD/mã thuế/tài khoản.

| Bản nháp local | Giây sinh thật | Luồng |
| --- | --- | --- |
| caption | 23.86 | Sinh → sửa → kiểm → xác nhận lưu; không đăng |
| video_script | 50.84 | Sinh → sửa → kiểm → xác nhận lưu; không đăng |

Writer: unsloth/Qwen3-4B-Instruct-2507-GGUF, revision a06e946bb6b655725eafa393f4a9745d460374c9. Prompt chỉ có brief được cấp quyền, không JWT/khóa/ngân sách nội bộ. Có luật đánh dấu công dụng/ưu đãi chưa có nguồn; người dùng phải rà. Hai lần đo demo không phải benchmark chất lượng/độ trễ toàn miền.

CPU serving kiểm toàn bộ 28 test: nhãn khớp GPU 100,00%, max probability delta 0.00044680. Đây là tương đương runtime, không accuracy mới. Nguồn kiểm live trước kích hoạt. Không tự đổi quyền, duyệt hoặc đăng nội dung.

### 6.1. Theo dõi vòng đời

Ledger lưu dự báo đầu tiên đủ điều kiện theo model/KOC; Actual đúng kỳ7ngày đến sau dự báo và có nguồn. Job5phút đối chiếu; không dùng khoảng nhập tay làm forecast. Offer được giữ riêng, phí thiếu null; kết quả không cộng kỳ chồng lặp. Sai lệch=(Actual−Predicted)/Predicted, cảnh báo trị tuyệt đối>9%. MAPE>10% trong3tuần hoặc coverage<70% trong4tuần hoàn chỉnh, tối thiểu5mẫu/tuần, tạo yêu cầu train có bằng chứng. Bỏ Actual0 khỏi MAPE/Predicted0 khỏi bias; thiếu/đứt tuần chưa đủ điều kiện. Không tự chạy Colab,trả phí,kích hoạt. Hai nhánh đã kiểm SQL RAM; live0dự báo hợp lệ/tuần/cảnh báo, chưa nghiệm thu shadow3/4tuần thật.

## 7. Kiểm thử và khoảng trống nghiệm thu

790 kiểm thử backend/AI qua, 0 lỗi; có một cảnh báo deprecation Starlette/httpx. Browser Supabase thật đã kiểm bốn vai trò ở 1440/390 px, không lỗi JavaScript trên các màn đã kiểm. V16 QA kiểm map, bộ lọc brief, nhóm gợi ý, tạo chiến dịch, shortlist và lưu kịch bản khi phí null. Marketing QA đã tạo, sửa và lưu caption/kịch bản local, gọi kiểm nội dung thành công, không xuất bản. Numeric QA kiểm định dạng, đơn vị, preset nhanh, min/max, reset và lỗi nghiệp vụ. Số test phần mềm không phải độ chính xác AI.

QA chỉ ghi campaign demo có nhãn loại khỏi train; không đăng,duyệt hoặc ghi số liệu KOC giả. Chờ giao diện tải xong trước ảnh nghiệm thu. Có lỗi điều khiển cell/trình chọn tệp đã xử lý, không tuyên bố mọi thao tác thành công ngay lần đầu.

| Còn thiếu | Bằng chứng cần |
| --- | --- |
| Forecast views/engagement/ER/PF | Có CatBoost pilot xếp hạng view growth 18–30h; thiếu coverage KOC, outcome campaign, calibration và forecast target đúng kỳ |
| Ranker học outcome | Relevance/outcome gold,NDCG@5; cosine chưa thay được |
| Sentiment/intent/risk miền KOC | Gold độc lập,IAA,precision/recall miền đích |
| Shadow/drift thật | Có mã/job/queue; chưa đủ chuỗi forecast/Actual đúng nguồn và tuần |
| Khái quát hóa19ngành | Holdout mới/nhiều seed; benchmark nhỏ đã dùng lại |

Kiểm kê lịch sử hiện tại: 2.294 quan sát bài đăng, 98 bài/21 KOC được đo ở tuổi 6–8 ngày; chỉ 9 mục tiêu có ít nhất 10 bài lịch sử trước lúc đăng. Chưa phê duyệt forecast. Checklist có 232 yêu cầu; số yêu cầu không phải số đã hoàn thành. Đối chiếu HTML v16 tại [AI_V16_COVERAGE.md](AI_V16_COVERAGE.md).

### Pilot xếp hạng đà tăng lượt xem — 26/12/2026

Model CatBoost GPU được train trên Tesla T4 ở Google Colab từ ViTIED. Dữ liệu tạo 3.762 cặp huấn luyện/validation và 293 cặp streaming test, không trùng video ID. Target là thay đổi `log1p(views)` giữa hai snapshot cách nhau 18–30 giờ; snapshot đầu không quá 30 ngày sau ngày đăng. Creator-group validation có 2.875/887 hàng và 221/63 creator. Xem [báo cáo pilot đầy đủ](reports/ai/viral_momentum_pilot_20261226.md).

Validation top-quintile precision/recall lần lượt 0,551/0,551, so với current ER 0,236/0,236. Streaming test là 0,847/0,427, nhưng positive prevalence đổi lên 0,399; streaming MAE 0,1369 log views và R² −0,076. Validation MAE 0,1023 không tốt hơn median baseline 0,0985. Vì vậy model chỉ xếp hạng pilot, không trả final views/viral probability và không thay cho forecast campaign.

Model active trong runtime, nhưng coverage sản phẩm thấp: 1/12 hồ sơ đầu danh bạ có 20 bài gần đây đủ input; 11/12 không có. 5/5 hồ sơ shortlist của chiến dịch QA hiện không có input hợp lệ và UI giải thích thiếu dữ liệu. Kiểm thử artifact portable CPU khớp đầu ra Colab với sai lệch tuyệt đối tối đa 0,0. Raw ViTIED không được lưu trong Supabase hoặc Git; repository nói dữ liệu dành cho nghiên cứu học thuật và chưa nêu license thương mại rõ. Có [phụ lục Word riêng để trích vào báo cáo đồ án](reports/ai/PHU_LUC_VIRAL_MOMENTUM_20261226.docx).

### Cập nhật gợi ý thương hiệu và kịch bản — 26/12/2026

Gợi ý cùng thương hiệu nay tách hai loại bằng chứng. Số lần KOC từng vào shortlist chỉ hiện để giải thích; nó không còn đẩy thứ hạng. Kết quả tương tác theo KOC chỉ được dùng nếu có nguồn khai báo, lượt xem lớn hơn 0, kỳ đo hợp lệ không nằm trong tương lai, và có ít nhất hai KOC cùng chiến dịch để đối chiếu. Điểm là phân vị trong chính nhóm đó, được trộn với thứ hạng ngữ nghĩa với trọng số tối đa 20%; đây không phải xác suất thành công và nguồn chưa được xác minh độc lập. Unit tests và endpoint Supabase demo đều chạy: HTTP 200, 3 gợi ý, `cold_start=true`, 0 lịch sử campaign được dùng vì campaign demo bị loại khỏi lịch sử học. Đây mới là kiểm tra cold-start, chưa kiểm chất lượng rank trên brand campaign thật có outcome.

Trong kịch bản, khi hồ sơ có tối thiểu 5 bài hợp lệ, web hiện P25–P75 cho lượt xem và tương tác lịch sử. Đây là khoảng giữa của các quan sát bài đăng, không phải khoảng tin cậy hay dự báo. Khi không đủ mẫu, giao diện nêu rõ và chỉ giữ mức trung vị lịch sử nếu có.

Local workstation có PyTorch CPU, còn thí nghiệm viral chạy trên Colab Tesla T4. Model category v4 vẫn active; category v6 chưa được thay thế. Pilot viral có artifact local runtime đã cài trong máy demo và registration active ở Supabase. Model artifacts không được commit; khi triển khai máy khác cần nhập lại bundle riêng và xác nhận local-ready.

## 8. Minh chứng và tái lập

| Thí nghiệm | Run ID | SHA-256 ZIP |
| --- | --- | --- |
| sentiment_gpu | 20261215T155425Z-3c68abcb | 7f933a47addc7e9968fc564d12d2391f619f1c4a4dfd2b9f65b769e8b3c3ba3f |
| category_visobert_v1 | 20261215T171858Z-5f8390ef | cc0c1caec124631ed277efc1dad31804f35533d7138e401d23bce57c26dd60a5 |
| category_e5_v1 | 20261216T051041Z-373779e8 | aea52a1e3d1a047bb3520e2c575053237df3336aad180c513f41933d9c65de61 |
| category_visobert_v2 | 20261216T055512Z-3431034b | a31819aa6b7156abeba2cfb55c29e79aa71f40a653dc78ddf0cb956b834cf352 |
| category_tfidf_v2 | 20261216T055257Z-4d22147b | 8ec71b60f569acc4a3e652cc96372950fe149073553763ed57f4417343d07117 |
| category_visobert_v3 | 20261220T123633Z-de0c8a64 | cea3d8bcf5356732b23615ca66deeb4d0179d267b53ba0da922b3afb2b16dd3e |
| category_tfidf_v3 | 20261220T125311Z-9c70aaa5 | 1d0fad31271caac6055aeef416c7d64f8ccd47e6a763cc87dc51e1851dae773d |
| category_visobert_v4 | 20261220T135717Z-2a8360ff | 09d17aae01744b09b729b8a0f48cb4daa3eb0ef040381f1ef1feeb1c7b318051 |
| category_tfidf_v4 | 20261220T140211Z-3b4b42f7 | c9534f326ddfb3bf6b192d64ee816e26ca932359773db8b536f9dce9c48f9ed3 |
| category_visobert_v5 | 20261225T040622Z-ba581640 | b91f2689eed5a2add707c12001faacee8873f19d9689230095474abd20195392 |
| category_e5_v5 | 20261225T042053Z-6fc37a2d | 96af8e61844788da452aed8a3d183d55b78dd2c63734c58ccdba2c3df558edd1 |
| category_visobert_v6 | 20261225T095046Z-3b73e11b | 10258fc4054431717cac6d854d502f5b48c3327afc3398ed8d3cba09badc5278 |
| category_tfidf_v6 | 20261225T095435Z-000592c5 | 1915a53b3274879bd7a54cd6e16028e92f6da90e7cf8167c9a5678fa8a256bbd |

| Artifact | Giá trị |
| --- | --- |
| Snapshot phục vụ | d262e52d-9eea-41a8-8ab6-0b4a602fba14 |
| Digest | 67e46de0d9942929d9d64864128bba7bf5b79ffe8a1bc050c52386c5e2a69970 |
| Snapshot mới nhất | b0643e9b-6d9e-4d08-9510-9b1751cd525f |
| Metadata | docs/reports/ai/experiments_19_industries.json |
| Kiểm thử | test-results\ai-v16-regression-20261225.xml |

```text
python -m apps.backend.scripts.attest_ai_dataset <approved.jsonl> --output <folder>
python -m apps.backend.scripts.build_category_gpu_colab --folder <folder>
python -m apps.backend.scripts.build_category_comparison --folder <folder>
# Colab T4: train, chọn checkpoint bằng validation, tải ZIP/report/hash
python -m apps.backend.scripts.install_transformer <model.zip> --sha256 <hash>
python -m apps.backend.scripts.verify_transformer_serving <model.zip> <approved.jsonl> --sha256 <hash> --output <proof.json>
# Kiểm nguồn live và quyết định phát hành riêng.
python -m apps.backend.scripts.export_latest_ai_evidence
python -m apps.backend.scripts.build_ai_report
```

Git giữ mã/notebook nguồn/metadata/biểu đồ/báo cáo. Corpus/weights/tài khoản/khóa riêng ngoài Git; máy khác cần artifact. Tài liệu [1–13] nêu phương pháp/nguồn gốc, điểm trong báo cáo là thực nghiệm dự án. BibTeX:docs/AI_REFERENCES.bib. Đối chiếu nguồn25/12/2026.

[1] Nam Nguyen, Thang Phan, Duc-Vu Nguyen, Kiet Nguyen (2023). ViSoBERT: A Pre-Trained Language Model for Vietnamese Social Media Text Processing. EMNLP, 5191–5207. DOI:10.18653/v1/2023.emnlp-main.315. https://aclanthology.org/2023.emnlp-main.315/

[2] Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder, Furu Wei (2024). Multilingual E5 Text Embeddings: A Technical Report. arXiv:2402.05672. https://arxiv.org/abs/2402.05672

[3] Kiet Van Nguyen, Vu Duc Nguyen, Phu Xuan-Vinh Nguyen, Tham Thi-Hong Truong, Ngan Luu-Thuy Nguyen (2018). UIT-VSFC: Vietnamese Students’ Feedback Corpus for Sentiment Analysis. KSE, 19–24. DOI:10.1109/KSE.2018.8573337. https://ieeexplore.ieee.org/document/8573337

[4] scikit-learn 1.6. LogisticRegression. https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html

[5] scikit-learn 1.6. TfidfVectorizer. https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html

[6] UIT NLP. Model card ViSoBERT: cấu hình và giấy phép. https://huggingface.co/uitnlp/visobert

[7] intfloat. multilingual-e5-small: prefix và encoder. https://huggingface.co/intfloat/multilingual-e5-small

[8] UIT NLP. Bản phân phối UIT-VSFC dùng trong thí nghiệm. https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback

[9] Qwen Team. Qwen3-4B-Instruct-2507. https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

[10] Unsloth. GGUF Q4_K_M. https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF

[11] ggml-org. llama.cpp b13708. https://github.com/ggml-org/llama.cpp/releases/tag/b13708

[12] Cục Thông tin điện tử và Chuyển đổi số. Bộ dữ liệu KOLs, MCN và Influencers; CSV công khai UTF-8, ghi ngày xuất bản 01/07/2025. Chỉ tham khảo nguồn hồ sơ, không dùng để train caption. https://kol.gov.vn/data/kol

[13] Mai Ngoc Ho et al. (2025). ViTIED: A Vietnamese TikTok Influencer Engagement Dataset and Big Data-Driven Predictive Framework. RIVF 2025. Dùng cho pilot riêng xếp hạng tăng trưởng view; không dùng trong thí nghiệm 19 ngành; repository giới hạn mục đích học thuật. https://ieeexplore.ieee.org/abstract/document/11365168

[14] Liudmila Prokhorenkova et al. (2018). CatBoost: unbiased boosting with categorical features. NeurIPS. https://proceedings.neurips.cc/paper_files/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html
