# Phụ lục kết quả AI — 25/12/2026

Đối chiếu cùng snapshot/holdout 19 ngành, các run v3–v6 dùng lại 32 caption validation và 28 test phát triển. Model v4 đang phục vụ; v5 và v6 là thí nghiệm. Test được dùng nhiều vòng để phát triển nên không độc lập. Mỗi ngành chỉ có 1–2 mẫu test.

| Model | Snapshot (train/val/test) | Validation Macro-F1 | Test Accuracy | Test Macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| ViSoBERT v3 | 481 (421/32/28) | 76,14% | 85,71% | 77,02% |
| ViSoBERT v4 — đang phục vụ | 495 (435/32/28) | 82,81% | 85,71% | 80,35% |
| ViSoBERT v5 — không phát hành | 505 (445/32/28) | 77,89% | 78,57% | 74,04% |
| ViSoBERT v6 — Colab đã train, ZIP chưa tải | 526 (466/32/28) | 87,37% | 78,57% | 72,28% |

v4 run `20261220T135717Z-2a8360ff`, Tesla T4, chọn epoch 7/9; validation cao hơn v3 (76,14%), TF-IDF (77,02%) và E5 cố định (70,88%). Test Acc24/28; Wilson 95% khoảng xấp xỉ 68–94%, cho thấy tập này còn rất bất định. v4 model ZIP SHA-256 `09d17aae01744b09b729b8a0f48cb4daa3eb0ef040381f1ef1feeb1c7b318051`; CPU phục vụ khớp nhãn Colab 28/28, max probability delta `0.0004467964`, nguồn Supabase kiểm trước khi kích hoạt.

v5 run `20261225T040622Z-ba581640`, T4, chọn epoch 6/8. Baseline validation chọn frozen multilingual E5 + Logistic Regression ở 70,88%; nhưng baseline test Macro-F1 75,44% cao hơn ViSoBERT v5 74,04%. Cả hai số là 28 mẫu phát triển, không đủ để nói khác biệt có ý nghĩa.

v6 run `20261225T095046Z-3b73e11b`, Tesla T4, Torch `2.14.1+cu130`, CUDA 13.0, seed 42, AdamW learning rate 3e−5, weight decay 0,01, batch 16, accumulation 2 (effective batch 32), max length 128, FP16, tối đa 10 epoch, patience 2. Chọn epoch 8/10 theo validation. Training mất 68,35 giây, không gồm tải dữ liệu/artifact. 526 caption gồm 466 train,32 validation,28 test.

| Đối chứng cùng snapshot v6 | Validation Macro-F1 | Test Accuracy | Test Macro-F1 |
| --- | ---: | ---: | ---: |
| TF-IDF char Logistic Regression (được chọn theo validation) | 77,72% | 75,00% | 71,58% |
| Frozen multilingual E5 + Logistic Regression | 70,53% | — | — |
| ViSoBERT fine-tune toàn bộ | 87,37% | 78,57% | 72,28% |

Notebook chọn ViSoBERT bằng validation. Test cho thấy điểm v6 giảm so v4 dù validation tăng. Đây là dấu hiệu kiểm định còn nhiễu/khả năng quá khớp và cần test mới theo KOC hoặc thời gian. V6 model hash `10258fc4054431717cac6d854d502f5b48c3327afc3398ed8d3cba09badc5278`; baseline hash `1915a53b3274879bd7a54cd6e16028e92f6da90e7cf8167c9a5678fa8a256bbd`, đều được notebook in sau train. Browser chặn tải nhiều tệp; ZIP model/baseline chưa có trên máy nên chưa đối chiếu metadata bên trong, cài hoặc đăng ký. JSON report hai nhánh đã lưu trong `test-results/colab-gpu-19-v6/`.

## Phương pháp

ViSoBERT [1,6] khởi tạo từ model pretrained cho văn bản mạng xã hội Việt, rồi fine-tune encoder XLM-RoBERTa cùng đầu phân loại K lớp. Weighted cross-entropy dùng `w_c = sqrt(N / (K·n_c))` trên tập train; loss là tổng `−w_y log p(y|x)` chuẩn hóa tổng trọng số batch. AdamW, warmup tuyến tính, FP16 và gradient accumulation. Chọn epoch theo Macro-F1 validation; không fit bằng test.

Baseline TF-IDF char_wb 3–5 gram, tối đa 50.000 đặc trưng, sublinear TF [5], Logistic Regression class weight balanced, max_iter 1000, seed 42; chọn C bằng validation [4]. Baseline E5 dùng `intfloat/multilingual-e5-small` [2,7], giữ encoder cố định, trích embedding trên T4 và fit Logistic Regression trên CPU. Trích embedding bằng GPU không phải fine-tune encoder.

Metric: `Accuracy = correct/N`; `F1_c = 2TP/(2TP+FP+FN)`; `Macro-F1 = mean(F1_c)` trên 19 lớp. Ma trận nhầm lẫn được kiểm từ report/bundle khi artifact có sẵn. Xác suất model ngành chưa calibration.

## Dữ liệu và giới hạn

Snapshot v6 thêm 22 caption tiếng Việt đã rà thủ công từ nguồn công khai miễn phí. Một mẫu train cũ quá cửa sổ nguồn 365 ngày bị loại; ngày đăng không sửa và 32/28 holdout giữ nguyên. Rà 49 caption có bằng chứng ngôn ngữ yếu: 46 ít thông tin, 0 loại vì ngôn ngữ không phải tiếng Việt. Hashtag không dấu, từ mượn và tên sản phẩm vẫn có thể xuất hiện. Một trợ lý gán/rà nhãn; chưa có gold độc lập hoặc inter-annotator agreement.

Vì test phát triển nhỏ và được tái sử dụng, không nên kết luận 19 ngành đều đạt chất lượng cao. Cần thu thêm creator độc lập, gán nhãn hai người và phân xử bất đồng; giữ temporal/creator holdout mới; chạy nhiều seed và báo khoảng tin cậy theo lớp. Sentiment UIT-VSFC gồm 16.174 câu feedback sinh viên, khác miền comment KOC. Không có model forecast đủ dữ liệu theo kỳ hoặc learned outcome ranker; không tự tạo outcome để báo số.

Audit nguồn mở ngày 25/12 ghi nhận 39 video tiếng Việt mới sau khi loại trùng, nhóm gợi ý ngành xung đột và ID đã có trong V6; tất cả vẫn chờ rà nhãn, chưa mẫu nào được duyệt train. 5 ngành chưa có ứng viên mới trong lô này. 31 đầu mối tìm nguồn khác vẫn chờ xác minh và chưa phải caption thu thập. Vì vậy số liệu trong bảng trên không đổi. Chi tiết đếm lại được ở [kiểm toán dữ liệu mở rộng](AI_DATA_ENRICHMENT_AUDIT_20261225.md) và JSON máy đọc `docs/reports/ai/ai-data-enrichment-audit-20261225.json`.

## Tham khảo

[1] Nguyen, N., Phan, T., Nguyen, D.-V., & Nguyen, K. (2023). ViSoBERT: A Pre-Trained Language Model for Vietnamese Social Media Text Processing. EMNLP, 5191–5207. [ACL Anthology](https://aclanthology.org/2023.emnlp-main.315/).

[2] Wang, L. et al. (2024). Multilingual E5 Text Embeddings: A Technical Report. [arXiv:2402.05672](https://arxiv.org/abs/2402.05672).

[3] Nguyen, K. V. et al. (2018). UIT-VSFC: Vietnamese Students’ Feedback Corpus for Sentiment Analysis. KSE, 19–24. [IEEE DOI 10.1109/KSE.2018.8573337](https://ieeexplore.ieee.org/document/8573337).

[4] [scikit-learn LogisticRegression 1.6](https://scikit-learn.org/1.6/modules/generated/sklearn.linear_model.LogisticRegression.html). [5] [scikit-learn TfidfVectorizer 1.6](https://scikit-learn.org/1.6/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html). Model cards and full BibTeX [1–13](AI_REFERENCES.bib). [12] [KOL.gov.vn — dữ liệu KOLs, MCN và Influencers](https://kol.gov.vn/data/kol), ghi ngày xuất bản 01/07/2025; chỉ tham khảo nguồn hồ sơ, không dùng huấn luyện.
