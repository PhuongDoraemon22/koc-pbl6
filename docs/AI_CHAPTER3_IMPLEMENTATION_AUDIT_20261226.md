# Đối chiếu Chương 3 với code AI — 26/12/2026

Tài liệu này đối chiếu Chương 3 trong `Bao_cao_KOC_AI_PBL6_Chuong1-4.docx` với code hiện tại. Chương 3 có nhiều câu được viết ở giai đoạn thiết kế, vì vậy không phải mọi khác biệt đều cần sửa code; một số cần cập nhật báo cáo để phản ánh triển khai mới hơn.

## Kết quả đối chiếu

| Nội dung Chương 3 | Code hiện tại | Kết luận |
|---|---|---|
| 3.2: dataset ngành, quy trình duyệt snapshot | `studio/ai_datasets.py`, các migration và notebook Colab; ViSoBERT v4 đang phục vụ | Đã triển khai. Các câu “chưa train” trong báo cáo là nội dung cũ, cần thay bằng số liệu hiện hành. |
| 3.3.1–3.3.2: chuẩn hóa, vector và cosine | `studio/ai.py` dùng multilingual-E5, so brief với caption có nguồn và lấy trung bình tối đa ba cosine cao nhất | Đã có. Cách triển khai là top-3 theo từng bài, khác mô tả cũ về trung bình vector caption; cập nhật văn bản/bảng cho đúng. |
| 3.3.3: ngành, Cons, sentiment | ViSoBERT ngành và sentiment; analyzer tính phân bố, Cons trên mẫu và Scmt khi có bình luận | Đã nối vào phân tích hồ sơ. Chưa có gold độc lập miền KOC; không ghi accuracy KOC. |
| 3.4.1: chọn bài trong cửa sổ | Lấy bản đo mới nhất, tối đa 20 bài. Khi thiếu 10 bài 90 ngày, hệ thống dùng lịch sử có nguồn và gắn `history_fallback` | Hành vi sản phẩm đã mở rộng so với báo cáo cũ “không dùng bài cũ hơn”. Giữ fallback có nhãn; sửa đặc tả/report để phản ánh chính sách hiện hành. |
| 3.4.2–3.4.3: ER, AF, percentile | `modules/metrics.py`: trung vị ER/AF, AF theo công thức và midrank percentile trong cohort; thiếu thành phần thì null | Đã có; ER công khai ER3 có like/comment/share, ER đầy đủ theo SRS cần saves. Ghi rõ phạm vi này trong báo cáo. |
| 3.4.4: PP và CES | `passion_point()` và `content_creation_score()`; `studio/ai.py::analyze()` tính Sim, Cons, Sent, Q, Scmt, DR, Act từ mẫu hiện có | Đã có tính toán trên mẫu. Không đồng nghĩa bao phủ toàn bộ 12 tháng/khán giả; thiếu bất kỳ đầu vào nào thì điểm là null. |
| 3.4.5: PF | Analyzer chỉ nhận PF khi model ER forecast active, source-ready và đầu vào đạt điều kiện | Chưa có forecast ER đủ điều kiện trong dữ liệu live hiện tại, nên PF vẫn null. ER lịch sử và CatBoost tăng view sớm không thay thế PF. |
| 3.4.6 và 3.5.3 bước 5: phí 25%/40% | Gợi ý hồ sơ đã trả tỷ trọng phí; trước đối chiếu này, ranker brief chưa loại hồ sơ trên 40% ngân sách | Đã bổ sung: nếu có campaign budget dương và phí tham khảo, tỷ trọng >25% được cảnh báo, >40% bị loại khỏi gợi ý mặc định; API trả danh sách và lý do loại. Phí chưa biết không bị suy diễn. Shortlist thủ công không bị chặn. |
| 3.5.1: Fit và trọng số | `modules/metrics.py::fit_score()` có đủ 5 bộ trọng số, fallback Cân bằng và trả null nếu thiếu thành phần. `studio/ai.py::analyze()` ghép AF/PP/CES/PF rồi gọi hàm | Công thức có trong code. Vì PF forecast chưa đạt điều kiện nên Fit thật hiện null; không chia lại trọng số. |
| 3.5.2: Contrib | Hàm `fit_score()` nhận trung bình nhóm và trả `w × (score − mean)`; API có `fit_policy.contributions` | Đã bổ sung hiển thị công thức và khung giải thích trên panel. Giá trị chỉ hiện khi có Fit và trung bình nhóm đủ cả bốn yếu tố; hiện tại thường chưa có vì PF/mean vector chưa đủ. Không gán 0 hoặc dùng baseline giả. |
| 3.5.3: xếp hạng cuối bằng Fit | Discovery hiện xếp theo multilingual-E5 cosine và giải thích bài nguồn. Fit thiếu PF | Chưa thể thay thứ tự discovery thành Fit mà không bịa PF. Web ghi rõ cosine không phải Fit; Fit-based ranking chỉ dùng khi bốn thành phần thật cùng đủ. |
| 3.5.4: ví dụ số giả định | Test số học `test_srs_fit_example_and_explanation_identity` kiểm Fit 89,15 và tính đóng góp khi cấp trung bình nhóm | Có thể giữ nguyên là ví dụ số học giả định; không mô tả là kết quả KOC live. |
| 3.5.5–3.7: ranker học và đánh giá | Chưa có tập relevance brief–KOC độc lập; đã có kết quả phân loại, sentiment và pilot CatBoost riêng | Báo Precision@K/NDCG@K cho ranker KOC là chưa có. Chèn đúng các bảng kết quả supervised/pilot và ghi rõ bài toán nào chưa có metric. |

## Bổ sung code trong lượt này

1. `apps/backend/app/modules/studio/ai.py`: áp dụng rule ngân sách 25%/40% ở `/api/v1/ai/recommend` và gợi ý theo thương hiệu. Hồ sơ có phí tham khảo vượt 40% ngân sách campaign bị loại khỏi gợi ý mặc định; phản hồi có danh sách và lý do. Hồ sơ 25–40% vẫn hiển thị kèm cảnh báo. Không có campaign budget hoặc phí thì không suy ra tỷ lệ.
2. `apps/web/static/js/marketing/ai-assistant.js`: hiển thị ngân sách tham chiếu, số KOC loại theo ngưỡng và danh sách/lý do; card KOC còn lại hiển thị cảnh báo trên 25%.
3. `apps/backend/app/modules/studio/ai.py`: chặn cosine về `[0,1]` để khớp công thức Sim trong Chương 3.
4. `apps/web/static/js/marketing/koc-views.js`: hiển thị công thức Fit và khung đóng góp theo `Contrib = trọng số × (điểm KOC − trung bình nhóm)` khi API cung cấp đủ dữ liệu; nếu thiếu thì nêu điều kiện thay vì tạo số.

## Vì sao Fit chưa ra số

`fit_score()` đã được viết và kiểm tra bằng ví dụ số học; đây không phải lý do tạo điểm cho hồ sơ. Trong luồng phân tích, AF có thể lấy từ chỉ số nguồn, PP/CES cần dữ liệu nội dung/bình luận đủ điều kiện, còn PF cần model ER forecast cho đúng kỳ. Hiện model ER forecast chưa được nghiệm thu và nhiều hồ sơ thiếu bài/bình luận gần đây; vì vậy `missing` chứa PF và Fit null theo đúng quy tắc Chương 3. Module discovery vẫn dùng cosine cho relevance và không đổi tên cosine thành Fit.

Đóng góp Contrib cũng cần trung bình cohort của đủ AF, PP, CES, PF. Hàm số học hiện hỗ trợ tham số `means`, nhưng luồng live chưa tạo được vector trung bình hợp lệ cho cả bốn yếu tố. UI chỉ mở bảng khi API có đầy đủ đóng góp; không dùng 50 làm trung bình mặc định hoặc coi thiếu là 0.

## Câu đề nghị thay trong báo cáo

- Thay câu đầu Chương 3 “mã hóa văn bản, phân tích cảm xúc, dự đoán tỷ lệ tương tác và huấn luyện mô hình mới ở mức thiết kế” bằng trạng thái cập nhật: E5/ViSoBERT đã tích hợp; category/sentiment có benchmark riêng; PF/Fit và ranker outcome chỉ được trả khi đủ điều kiện dữ liệu.
- Cập nhật Bảng 3.2 theo các trạng thái trong bảng đối chiếu ở trên.
- Cập nhật 3.3.2 thành “E5 đóng băng, top-3 cosine theo bài có nguồn”; không ghi là encoder đã fine-tune.
- Cập nhật 3.4.1 để ghi fallback lịch sử có gắn cờ; đây là hành vi hiện hành của web, không đại diện cửa sổ 90 ngày.
- Cập nhật 3.5.2: code/UI có hợp đồng hiển thị Contrib, nhưng kết quả live chưa có vì thiếu đủ Fit và means; ví dụ test số học là dữ liệu giả định.
- Cập nhật 3.5.3: E5 đang sắp xếp gợi ý theo nội dung; Fit chưa thể sắp xếp khi PF null. Bổ sung rule phí 25%/40% đã tích hợp.
- Cập nhật 3.7: không điền Precision@K/NDCG@K nếu chưa có relevance gold; dùng metric thật của category/sentiment/CatBoost và tách coverage production.

## Thẩm định sau thay đổi

Chưa chạy test suite theo chỉ dẫn môi trường hiện tại. Các thay đổi cần được QA qua bộ AI/backend hiện có, kiểm tra hai trường hợp recommendation có campaign budget/không có budget, phí 25–40%, phí trên 40%, phí null, và xác nhận UI Contrib không hiển thị điểm giả khi thiếu means.
