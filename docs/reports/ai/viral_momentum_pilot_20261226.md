# Thí nghiệm pilot xếp hạng đà tăng lượt xem

Ngày chạy: 26/12/2026. Mục đích của thí nghiệm là kiểm tra liệu các snapshot đầu bài TikTok có xếp hạng được bài tăng lượt xem sớm hay không. Đây là pilot học thuật, không phải model dự báo hiệu quả chiến dịch.

## Dữ liệu và cách tạo nhãn

- Nguồn: [ViTIED](https://github.com/dthn-anna/ViTIED), bộ dữ liệu nghiên cứu TikTok Việt Nam. README giới hạn dữ liệu vào nghiên cứu học thuật; repository không có file license rõ ở thư mục gốc. Vì vậy không đưa CSV gốc vào Git, Supabase hay bản phân phối sản phẩm.
- CSV huấn luyện có 29.636 dòng gốc, 372 creator; CSV streaming riêng có 5.114 dòng gốc, 360 creator.
- Lọc thành 3.762 cặp huấn luyện/validation và 293 cặp streaming test. Hai tập không trùng video ID.
- Mỗi cặp là hai snapshot của cùng video cách nhau 18–30 giờ; snapshot đầu không quá 30 ngày sau khi đăng.
- Target: `log1p(view_sau) - log1p(view_đầu)`. Bài ở top 20% target của tập train được xem là “tăng lượt xem sớm” để tính precision/recall top-quintile. Không dùng nhãn “viral” hoặc outcome chiến dịch.
- Feature: lượt xem/thích/bình luận/chia sẻ/lưu, follower, ER và view/follower tại snapshot đầu, tuổi bài, đặc trưng caption, hashtag, giờ/ngày đăng và nhóm chủ đề.

## Mô hình và quy trình huấn luyện

Model: CatBoost GPU regression trên target log-growth. Chạy trên Google Colab Tesla T4. Creator-group split giữ creator giữa train và validation tách nhau. Duyệt depth 4/6/8 với early stopping; chọn depth 6, 168 iteration, learning rate 0,05, L2 3, seed 42. Không dùng tập streaming để chọn hyperparameter.

Artifact portable là CatBoost JSON; evaluator Python CPU của dự án so khớp đầu ra Colab với sai lệch tuyệt đối tối đa **0,0** trên tập parity. Model được import/kích hoạt trong Supabase với run ID `20261226T061859Z-vitied24h`; runtime chỉ tính điểm khi đủ nguồn và bộ đếm quan sát.

## Kết quả

### Validation theo creator

2.875 cặp train từ 221 creator; 887 cặp validation từ 63 creator. Tập validation có tỷ lệ top-quintile thực tế 20,07%.

| Phương pháp | Precision top 20% | Recall top 20% | MAE log-growth | RMSE log-growth | R² |
| --- | ---: | ---: | ---: | ---: | ---: |
| CatBoost GPU | 0,551 | 0,551 | 0,1023 | 0,2853 | 0,366 |
| Xếp hạng theo ER hiện tại | 0,236 | 0,236 | — | — | — |
| Xếp hạng theo lượt xem hiện tại | 0,118 | 0,118 | — | — | — |
| Dự đoán median growth | — | — | **0,0985** | 0,3676 | −0,053 |

CatBoost tăng khả năng chọn đúng top-quintile so với hai baseline xếp hạng, nhưng MAE kém hơn baseline median 0,0039 log-growth. Vì vậy chỉ dùng score để xếp hạng pilot; không coi độ lớn score là dự báo định lượng đã hiệu chuẩn.

### Streaming test độc lập theo file

293 cặp từ 93 creator, không trùng video ID với tập train/validation. Tỷ lệ top-quintile theo ngưỡng train là 39,93%, khác đáng kể so với validation.

| Phương pháp | Precision top 20% | Recall top 20% | MAE log-growth | RMSE log-growth | R² |
| --- | ---: | ---: | ---: | ---: | ---: |
| CatBoost GPU | 0,847 | 0,427 | 0,1369 | 0,3925 | −0,076 |
| Xếp hạng theo ER hiện tại | 0,441 | 0,222 | — | — | — |
| Xếp hạng theo lượt xem hiện tại | 0,271 | 0,137 | — | — | —

Precision tăng trên file này nhưng recall giảm so với validation và base rate thay đổi. R² âm cùng MAE chưa tốt hơn baseline median cho thấy chưa được coi là forecast tổng quát hoặc ổn định giữa nguồn.

## Kiểm tra trên dữ liệu sản phẩm

- Runtime model active, local-ready và nguồn feature sẵn sàng.
- Trong 12 hồ sơ đầu danh bạ, 1 hồ sơ có 20 bài gần đây đủ feature để tính điểm; 11 hồ sơ còn lại không có bài đủ điều kiện.
- 5/5 KOC trong shortlist chiến dịch QA không có bộ snapshot đủ nguồn và số đo; giao diện giải thích thiếu dữ liệu và không sinh điểm.
- Kiểm tra này chứng minh đường chạy model và kiểm tra đầu vào, không phải đánh giá độ chính xác trên 366 KOC của sản phẩm.

## Giới hạn và quyết định dùng

Model chỉ hỗ trợ xếp hạng đà tăng view rất sớm, horizon 18–30 giờ giữa hai snapshot. Nó không dự đoán final views, ER chiến dịch, đơn hàng, doanh thu, ROAS hay xác suất viral. Kết quả chưa được hiệu chuẩn; dữ liệu nguồn không chứng minh creator overlap/độ đại diện cho KOC.AI; 1/12 có input cho thấy coverage sản phẩm thấp. Không dùng model để tự duyệt hoặc chuyển trạng thái nghiệp vụ.

ViTIED được ghi nhận là dữ liệu nghiên cứu; README nói mục đích học thuật và không có điều khoản cấp quyền thương mại rõ ràng. Artifact chỉ phục vụ demo học thuật của đồ án; không phân phối raw CSV, không quảng bá đây là model thương mại hoặc model đã xác minh trên toàn bộ KOC Việt Nam.

## Tài liệu tham khảo

- Ho et al. (2025), *ViTIED: A Vietnamese TikTok Influencer Engagement Dataset and Big Data-Driven Predictive Framework*, RIVF 2025. [Repository dữ liệu](https://github.com/dthn-anna/ViTIED), [bài báo](https://ieeexplore.ieee.org/abstract/document/11365168).
- Prokhorenkova et al. (2018), *CatBoost: unbiased boosting with categorical features*, NeurIPS. [Bài báo](https://proceedings.neurips.cc/paper_files/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html), [tài liệu CatBoost](https://catboost.ai/docs/en/).
- Metadata thí nghiệm Colab, split, hash và baseline lưu trong `.local/ai-viral-momentum-report-colab.json` trên máy chạy; file riêng này không được commit vì gói nguồn có hạn chế phân phối.
