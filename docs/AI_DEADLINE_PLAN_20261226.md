# Kế hoạch chốt AI KOC.AI trước hạn nộp — 26/12/2026

Tài liệu này chọn phạm vi theo 12 nhóm AI đã gửi và tình trạng web hiện tại. Mục tiêu là có luồng dùng được, số liệu có thể bảo vệ trước hội đồng, và không gọi API AI ngoài. Dataset benchmark không được xem là dữ liệu KOC Việt Nam nếu không có KOC, campaign hoặc nhãn phù hợp.

## Quyết định trong ngày

1. Giữ ViSoBERT v4 làm model phân loại 19 ngành đang chạy. Không thay bằng v6: v6 có validation Macro-F1 cao hơn nhưng test Macro-F1 thấp hơn v4 trên test chỉ 28 mẫu.
2. Giữ ViSoBERT cảm xúc fine-tune UIT-VSFC ở trạng thái pilot; chưa gọi đó là cảm xúc bình luận KOC vì chưa có bộ gold của comment KOC.
3. Dùng E5 + bộ điểm giải thích được + ràng buộc nghiệp vụ cho discovery/matching. Không huấn luyện LightFM/LightGBM Ranker nếu chưa có nhãn chọn/từ chối KOC và outcome campaign.
4. Dùng luật và tối ưu tổ hợp cho compliance, budget, scenario. Không tạo dự báo hiệu suất thật từ dữ liệu minh họa hay từ dataset ngoại quốc.
5. Chỉ bổ sung caption ngành từ hàng chờ hiện có sau khi người duyệt xác nhận ngôn ngữ, nội dung, ngành và nguồn. Không biến nhãn model gợi ý thành ground truth.
6. Không tải cả kho dữ liệu lớn trước deadline. Những bộ dưới đây chủ yếu là benchmark/đối chứng học thuật; không đưa record cá nhân hoặc dữ liệu scraped vào dữ liệu sản phẩm.

## Dataset đã xem và cách dùng

| Dataset | Nội dung/giấy phép theo dataset card | Quyết định cho KOC.AI |
| --- | --- | --- |
| [TikTok Creator and Video Engagement 1M](https://huggingface.co/datasets/lingbow/tiktok-video-engagement-1m) | 1.035.817 video, 4.926 creator, bảng engagement theo ngày; card đánh dấu English và CC BY-NC 4.0 | Không dùng train discovery/19 ngành hoặc production KOC Việt Nam. Có thể trích dẫn làm hướng baseline time-series sau này; không dùng metric quan sát như nhãn campaign outcome. |
| [TikTok Videos Users Info](https://huggingface.co/datasets/EinzzCookie/tiktok-videos-users-info) | Parquet khoảng 3,87 GB; card tự ghi MIT và dữ liệu crawl công khai | Không tải trước deadline. MIT của bản phát hành không tự giải quyết nguồn gốc/quyền với dữ liệu nền tảng; ngôn ngữ và tính đại diện Việt Nam chưa được xác nhận. |
| TikTok 5.6B Videos | Kho rất lớn, đa quốc gia, không phải tập KOC Việt Nam đã kiểm duyệt | Bỏ khỏi đồ án hiện tại: không khả thi về tải/kiểm tra và không tăng chất lượng nhãn cần thiết. |
| [ViMRHP](https://huggingface.co/datasets/trucmtnguyen/ViMRHP) | Review tiếng Việt và điểm helpfulness; 26,2 GB; CC BY-NC-ND 4.0 | Không dùng làm nhãn KOC hay đưa vào sản phẩm. Bài toán review helpfulness khác matching KOC; license hạn chế dẫn xuất và phi thương mại. Chỉ tham khảo bài báo nếu cần nêu related work. |
| [ViHoRec](https://huggingface.co/datasets/MinhDS/ViHoRec) | 18.267 tương tác user–hotel, benchmark recommendation; CC BY-NC 4.0 | Dùng để giải thích/benchmark thuật toán recommender trên miền khách sạn nếu đủ thời gian, không chuyển tương tác hotel thành tương tác brand–KOC và không báo metric đó là chất lượng KOC.AI. |
| [UIT-ViLipBTA](https://huggingface.co/datasets/visolex/UIT-ViLipBTA) | 4.336 comment TikTok về dưỡng môi, ABSA; CC BY-NC-SA 4.0 | Dùng cho một thí nghiệm sentiment/aspect rất hẹp nếu báo cáo có chỗ; không đại diện mọi ngành và không dùng làm bằng chứng sentiment toàn bộ creator. Không đổi model phục vụ mặc định trong ngày cuối. |
| [Vietnamese Social Comments](https://huggingface.co/datasets/vanhai123/vietnamese-social-comments) | 4.896 comment, positive/negative/neutral/toxic; CC BY-NC 4.0, cần được duyệt quyền truy cập | Không phụ thuộc vào bộ gated cho bản nộp ngày mai. Hợp nghiên cứu sentiment/toxicity hơn là KOC ranking. |
| [Vietnamese Comment Sentiment](https://huggingface.co/datasets/minhtoan/vietnamese-comment-sentiment) | Card nêu tiếng Việt và text classification; README không nêu rõ license | Chưa đưa vào train cho tới khi license và quy tắc dùng được xác nhận. |
| [ViSFD](https://huggingface.co/datasets/visolex/ViSFD) | 11.122 review smartphone, 10 aspects và 3 polarity; card yêu cầu liên hệ khi dùng thương mại | Không dùng như sentiment chung của KOC. Có thể làm benchmark ABSA miền smartphone, nhưng không phục vụ luồng sản phẩm hiện tại. |
| [Social Instagram Marketing](https://huggingface.co/datasets/avihayamor/social-instagram-marketing) | 1.447 mẫu marketing tổng hợp bằng AI, bằng tiếng Anh; CC BY 4.0 | Không fine-tune nội dung tiếng Việt bằng corpus English tổng hợp. Chỉ tham khảo schema brief–caption–CTA, không dùng làm ground truth. |

## 12 nhóm chức năng: phần có thể nghiệm thu và phần cần ghi giới hạn

| Nhóm | Hướng chốt cho bản nộp | Bằng chứng/giới hạn cần ghi |
| --- | --- | --- |
| 1. KOC Discovery | E5/semantic retrieval, bộ lọc nghiệp vụ và giải thích theo dữ liệu hồ sơ | Web đã có luồng discovery; ranking hiện dựa cosine/content, chưa phải ranker học từ outcome. |
| 2. Campaign-to-KOC | Ghép brief với nội dung/ngành/giá/hiệu suất/rủi ro; cho người dùng xác nhận shortlist | Ghi rõ thành phần có dữ liệu; thiếu giá thì không suy ra Budget Fit; không gọi score là xác suất thành công. |
| 3. Brand-to-KOC | Semantic retrieval kết hợp thứ hạng với lịch sử shortlist cùng thương hiệu ở chiến dịch đã kết thúc | Đã có heuristic có giải thích; chưa đủ tương tác để tuyên bố collaborative filtering hoặc BPR đã train. |
| 4. KOC Profile Analytics | ViSoBERT 19 ngành v4, trụ cột và chủ đề theo tháng từ bài quan sát, audience trong hồ sơ, sentiment pilot | Tỷ lệ chỉ mô tả mẫu lưu; thiếu hồ sơ/số liệu thì hiện “chưa có dữ liệu”; sentiment comment chưa có gold set riêng. |
| 5. Authenticity & Brand Safety | Rule-based flags, nguồn/chất lượng hồ sơ, cảnh báo cần người kiểm tra | Không kết luận gian lận; chưa có ground truth anomaly/fraud để báo precision/recall. |
| 6. Performance Prediction | Hiển thị trạng thái chưa đủ dữ liệu và thu actual theo kỳ | Không phát hành forecast model. Dataset TikTok global/English không thay actual campaign Việt Nam. |
| 7. Scenario Optimization | Tạo và so sánh tối đa 3 kịch bản có ràng buộc | Kết quả là mô phỏng/đề xuất theo giả định công khai, không phải kết quả dự báo được học. |
| 8. Budget Optimization | Chọn tổ hợp trong ngân sách, cảnh báo vượt ngưỡng, giữ khoản phí thiếu là unknown | Đây là tối ưu/rule minh bạch; không gán “AI đã học ROI” khi không có outcome. |
| 9. Content Review | Brief + semantic/category checks + luật, hiển thị thiếu sót và để người duyệt quyết định | Không tự đổi workflow hoặc tự approve nội dung. |
| 10. Brand Compliance | Kiểm hashtag, mention, CTA, disclosure và từ cấm bằng luật có bằng chứng | Nêu rõ rule-based validation; semantic model không thay tư vấn pháp lý. |
| 11. Post-Campaign Learning | Lưu prediction/actual có nguồn, hàng đợi đánh giá drift/retrain | Pipeline có, nhưng chưa đủ các tuần forecast/actual thật để công bố drift hay cải thiện online. |
| 12. Report Intelligence | Template chỉ đọc dữ liệu xác nhận, nêu thiếu dữ liệu và nguồn | Không để LLM tạo số liệu. Qwen local là pretrained, chưa fine-tune riêng cho KOC.AI. |

## Kết quả thực nghiệm được phép báo cáo

- Phân loại 19 ngành: ViSoBERT v4 fine-tune toàn bộ trên Colab T4; 495 caption, chia 435/32/28; validation Macro-F1 82,81%; test accuracy 85,71%, Macro-F1 80,35%. Test còn nhỏ, nên kết luận là pilot, không khẳng định tổng quát hóa cho toàn bộ KOC Việt Nam.
- Đối chứng: v6 validation Macro-F1 87,37% nhưng test Macro-F1 72,28%; TF-IDF char logistic regression validation 77,72%, test Macro-F1 71,58%. Không chọn v6 chỉ dựa validation.
- Sentiment: ViSoBERT fine-tune UIT-VSFC validation Macro-F1 86,13%, test accuracy 93,65%, Macro-F1 82,85%; đây là benchmark câu tiếng Việt, chưa phải gold test trên bình luận KOC.
- Các con số trên lấy từ [báo cáo thực nghiệm](AI_EXPERIMENT_REPORT.md). Không báo số từ prototype HTML hay dataset khác như thể là kết quả live của KOC.AI.

## Thứ tự làm từ nay đến hạn

1. Đóng băng model đang chạy và hoàn tất/kiểm tra các luồng AI đang hiện diện trong web; không đưa model chưa kiểm bundle vào production.
2. Chạy checklist theo vai trò trên brief → gợi ý KOC → shortlist → kịch bản → kiểm nội dung → duyệt → actual/report; kiểm các trường null và giải thích.
3. Chốt report với sơ đồ model–module, data split, macro-F1/accuracy, đối chứng, hạn chế và tham chiếu; ghi rõ tự train model nào và model nào chỉ pretrained/local.
4. Nếu còn thời gian, chỉ đánh giá một model hẹp trên bộ Việt Nam có nhãn/phép dùng rõ; không bắt đầu crawl diện rộng hoặc huấn luyện ranker/forecast thiếu outcome.
5. Commit/push branch sau khi tài liệu này được thêm vào phạm vi và secret scan được cập nhật.

## Tài liệu nguồn

- Danh sách 12 nhóm chức năng AI KOC.AI do người dùng cung cấp, 25/12/2026.
- Dataset cards Hugging Face được kiểm tra ngày 25/12/2026; các liên kết nằm trong bảng dataset.
- Trạng thái mã và benchmark của dự án: [AI_V16_COVERAGE.md](AI_V16_COVERAGE.md), [AI_EXPERIMENT_REPORT.md](AI_EXPERIMENT_REPORT.md), [AI_TRAINING.md](AI_TRAINING.md).
