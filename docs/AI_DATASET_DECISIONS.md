# Quyết định dùng dataset cho KOC.AI

Cập nhật: 26/12/2026. Tài liệu này phân biệt dữ liệu phù hợp để huấn luyện với benchmark học thuật và dữ liệu chỉ phù hợp làm hồ sơ tham chiếu. Không bộ nào được nhập vào production trước khi kiểm tra schema thực tế, trùng lặp, nhãn, nguồn gốc, quyền sử dụng và khả năng tách train/test theo creator hoặc thời gian.

## Nguồn gần với thị trường Việt Nam

| Nguồn | Giá trị tiềm năng | Quyết định hiện tại |
| --- | --- | --- |
| [ViTIED](https://github.com/dthn-anna/ViTIED), bài báo [IEEE](https://ieeexplore.ieee.org/abstract/document/11365168) | Dữ liệu influencer TikTok Việt Nam và video theo nhiều nhóm ngành. README GitHub và abstract IEEE có số liệu quy mô khác nhau; ghi lại phiên bản và cách đếm trước khi trích số. | Đã dùng một tập nghiên cứu riêng cho pilot xếp hạng đà tăng lượt xem sớm, không dùng cho snapshot phân loại 19 ngành. README giới hạn nghiên cứu học thuật; repository không có file license rõ ở thư mục gốc. Không đưa raw CSV vào sản phẩm/phân phối; không xem pilot là license thương mại. |
| [Vietnamese cosmetics two-tiered benchmark](https://github.com/UngHoangLong/A-Two-Tiered-Vietnamese-Benchmark-Dataset-for-TikTok-Engagement-Prediction-in-the-Cosmetics-Sector) | Nghiên cứu dự báo hiệu suất bài quảng cáo mỹ phẩm; repository mô tả 22.751 bài từ 82 KOL, Jan 2024–May 2025, có nhãn ER mục tiêu theo creator và bài đăng. | Dataset có vẻ hữu ích nhất cho thử nghiệm forecast trong ngành mỹ phẩm. Chỉ là benchmark ngành hẹp; phải xác minh file, công thức nhãn, thời điểm quan sát, split theo creator/thời gian và license trước khi huấn luyện. Không dùng kết quả đó làm forecast cho mọi ngành. |
| [KOL.gov.vn data](https://kol.gov.vn/data/kol) | Danh bạ KOL/Influencer và kênh, gồm follower/view/like. | Chỉ dùng sau khi xác định được thời điểm đo từng dòng và quyền sử dụng; không có comment/share/save hay caption để tính ER3/ER4 hoặc train NLP. |
| [SEACrowd ViSoBERT corpus](https://huggingface.co/datasets/SEACrowd/visobert) | Corpus tiếng Việt phục vụ tiền huấn luyện/self-supervised; không phải bộ nhãn sentiment hoặc KOC. Trang ghi CC BY-NC-4.0. | Không cần cho luồng hiện tại vì mô hình phân loại đã fine-tune; chỉ xem xét cho nghiên cứu tiền huấn luyện nếu điều kiện license và compute phù hợp. |
| [Nghiên cứu TikTok Việt Nam, 51 creator](https://fwps.ftu.edu.vn/2026/10/27/nghien-cuu-kham-pha-ve-co-che-noi-dung-va-tiep-thi-nguoi-anh-huong-tren-tiktok-nghien-cuu-dien-hinh-tai-viet-nam/) | Bài nghiên cứu mô tả corpus 4.052 video và 96.534 comment. Trang có khác biệt giữa phần tóm tắt tiếng Việt và tiếng Anh về mốc thời gian kết thúc thu thập. | Hiện dùng làm tài liệu tham khảo/related work. Chưa có đường dẫn corpus công khai được xác minh; không ghi rằng dữ liệu thô đã được dùng để train. |

## Kiểm tra nguồn bổ sung ngày 25/12/2026

- [Cổng dữ liệu KOL.GOV.VN](https://kol.gov.vn/data/kol) hiện mô tả 1.411 KOL/Influencer và 5.517 kênh, CSV UTF-8, công bố ngày 01/07/2025, gồm tên/nghệ danh, URL kênh, follower, view và like. Trang tự ghi giấy phép là “Dữ liệu công khai”, nhưng không nêu điều khoản cấp phép cụ thể.
- [Repository ViTIED](https://github.com/dthn-anna/ViTIED) mô tả hơn 400 creator và hơn 35.000 video, đồng thời giới hạn mục đích ở nghiên cứu học thuật. [Abstract IEEE](https://ieeexplore.ieee.org/abstract/document/11365168) mô tả gần 14.000 video. Dữ liệu được dùng cho pilot riêng về tăng trưởng view giữa hai snapshot, không dùng làm nhãn ngành hoặc corpus production. Repository chưa liệt kê file LICENSE ở thư mục gốc; raw CSV không được commit hoặc nhập vào Supabase.
- Snapshot đang chờ duyệt có 49 mẫu được rà soát ngôn ngữ; 46/49 bị đánh dấu ít thông tin và báo cáo ghi `independent_gold=false`. Đây chưa phải nhãn độc lập đủ tin cậy để tăng tập train. Không biến việc giữ lại ngữ cảnh tiếng Việt thành xác nhận ngành hàng.
- Kiểm kê cục bộ `data/raw/tiktok-public-videos` có 630 snapshot, 591 ID video duy nhất, 536 khóa creator; 24 ID xuất hiện lặp. Bản ghi có caption, ngày đăng, lượt xem/thích/bình luận/chia sẻ/lưu và `authorMeta.fans`, quan sát từ 15–25/12/2026. Các trường này hữu ích cho provenance và bổ sung chỉ số hồ sơ sau bước đối chiếu; chúng không có nhãn ngành độc lập, nên chưa được dùng làm mẫu train phân loại hoặc outcome.
- ViSoBERT category v4 tiếp tục được giữ active; category v6 chưa tải đủ artifact để kiểm SHA/CPU inference và test Macro-F1 thấp hơn v4 trên tập test phát triển nhỏ. Không thay v4 chỉ dựa trên validation score.

## Kiểm tra CSV công khai ngày 26/12/2026

- Link CSV tải được để kiểm tra schema; tệp có 2.333 dòng và các cột `name`, `nick_name`, `gender`, `identity_verified`, `channel_type`, `channel_name`, `channel_url`, `followers`, `views`, `likes`. Phần đếm trong trang công bố khác số dòng CSV; trong tệp chỉ 1.986 dòng có URL kênh, 1.431 có follower dương, 904 có view dương, 358 có like dương và 552 dòng ghi `identity_verified=true`.
- Không lưu CSV vào repository hoặc Supabase. Các dòng không có ngày đo riêng, comment/share/save, caption hay post ID. Không thể ghép an toàn với hồ sơ hiện tại, coi follower/view/like là số hiện hành, tính ER hay dùng làm nhãn train. Đây là nguồn tham chiếu có thể rà soát thủ công, không phải nguồn lấp đầy metric. Tệp audit tạm nằm trong `.local` và không thuộc bản bàn giao Git.
- Pilot viral momentum được train trên Google Colab Tesla T4 từ snapshot ViTIED; 3.762 cặp train/validation, 293 cặp streaming test, không trùng video ID. Report nêu rõ target, baseline, metrics và giới hạn sử dụng tại [viral_momentum_pilot_20261226.md](reports/ai/viral_momentum_pilot_20261226.md).

## Dataset bổ sung đã được nêu trong trao đổi

- **TikTok Creator and Video Engagement 1M**: quy mô lớn và engagement theo thời gian, nhưng không đại diện creator Việt Nam; license CC BY-NC và domain mismatch khiến nó không phải lựa chọn train production cho KOC.AI.
- **TikTok Videos Users Info**: dữ liệu lớn, song kích thước không thay thế xác minh ngôn ngữ, vùng, provenance và quyền đối với dữ liệu crawl.
- **TikTok 5.6B Videos**: quá lớn và đa quốc gia cho deadline này; không phù hợp để đưa trực tiếp vào pipeline hiện tại.
- **ViMRHP**: review helpfulness tiếng Việt, không phải hành vi chọn KOC hay campaign outcome; CC BY-NC-ND và quy mô tải lớn khiến không dùng làm nhãn matching.
- **ViHoRec**: benchmark user–hotel, có thể dùng để minh họa phương pháp recommender nhưng không thể chuyển metric hotel thành chất lượng KOC.
- **UIT-ViLipBTA, Vietnamese Social Comments, Vietnamese Comment Sentiment, ViSFD**: có ích cho sentiment/ABSA ở domain cụ thể. Cần kiểm tra điều khoản và domain; không lấy nhãn mỹ phẩm/smartphone làm nhãn cho mọi comment KOC.
- **Social Instagram Marketing**: corpus marketing tiếng Anh tổng hợp; chỉ tham khảo cấu trúc caption/CTA, không fine-tune sinh nội dung tiếng Việt bằng các mẫu này.

## Chọn hướng triển khai trước deadline

1. Tiếp tục dùng model category ViSoBERT v4 đang được chọn; không thay bằng checkpoint v6 có test Macro-F1 thấp hơn trên tập test phát triển nhỏ.
2. Giữ E5 retrieval cho discovery; không gọi cosine similarity là Fit hoặc xác suất thành công. Lịch sử thương hiệu chỉ dùng làm bằng chứng giải thích cho tới khi đủ outcome theo KOC.
3. Dùng viral momentum pilot chỉ để xếp hạng tăng view sớm khi snapshot đạt điều kiện; không dùng làm forecast views cuối, doanh thu, ROAS hoặc xác suất viral.
4. Với forecast hiệu quả chiến dịch, tiếp tục hiển thị dữ liệu lịch sử và trạng thái thiếu dữ liệu cho đến khi có outcome thực cùng split theo creator/thời gian, baseline và đánh giá hiệu chuẩn.
5. Báo cáo cần nêu rõ model tự fine-tune, model pretrained, luật nghiệp vụ, metric benchmark, nguồn, giấy phép và giới hạn chuyển domain. Không gọi dữ liệu chưa tải/chưa xác minh là dữ liệu đã train.
