# Kiểm toán dữ liệu mở rộng tiếng Việt — 25/12/2026

Báo cáo được tạo từ snapshot V6, hàng đợi rà soát caption và tệp snapshot công khai đã lưu trong dự án. Script tái tạo: `node apps/backend/scripts/ai_data_collection_audit.cjs`.

## Kết quả rà soát nguồn

- Snapshot V6: **526** mẫu, 19 ngành; chia 466 train, 32 validation, 28 test.
- Tệp snapshot TikTok công khai đã lưu: **630**, 591 mã video duy nhất; 630 được đánh dấu là HTML công khai, 0 ghi nhận nhà cung cấp trả phí.
- Hàng đợi mở rộng: **145** dòng; 137 dòng được đánh dấu tiếng Việt, 8 dòng không phải tiếng Việt; 143 mã video duy nhất.
- Sau khi bỏ bản trùng, nhóm có gợi ý ngành xung đột và ID đã có trong V6, còn **39** video tiếng Việt mới để rà nhãn; hiện **0** nhãn trong hàng đợi được duyệt cho train.

- Hai batch tìm nguồn v16 có **39** đầu mối công khai; 31 đang chờ xác minh trang nguồn, 8 không lấy được mẫu hoặc không qua kiểm tra nguồn. Đây chưa phải caption đã thu thập.

## Theo ngành

| Ngành | Train V6 | Validation V6 | Test V6 | Ứng viên tiếng Việt mới* |
|---|---:|---:|---:|---:|
| Chăm sóc cá nhân | 18 | 1 | 2 | 2 |
| Dành cho bé | 19 | 1 | 2 | 5 |
| Đồ chơi | 39 | 2 | 1 | 0 |
| Giày dép | 24 | 2 | 2 | 2 |
| May mặc | 17 | 1 | 2 | 1 |
| Mỹ phẩm | 16 | 2 | 1 | 3 |
| Nhà bếp | 24 | 2 | 1 | 3 |
| Nhà cửa | 21 | 2 | 1 | 3 |
| Phụ kiện | 22 | 2 | 2 | 4 |
| Phương tiện cơ giới | 14 | 2 | 1 | 2 |
| Quần áo nam | 31 | 2 | 2 | 5 |
| Quần áo trẻ em | 33 | 1 | 1 | 0 |
| Sức khỏe | 19 | 2 | 1 | 3 |
| Tạp hóa | 49 | 2 | 1 | 2 |
| Thể thao | 14 | 1 | 1 | 0 |
| Thiết bị điện tử | 16 | 2 | 2 | 0 |
| Thiết bị gia dụng | 50 | 2 | 1 | 2 |
| Thời trang nữ | 23 | 2 | 2 | 2 |
| Túi | 17 | 1 | 2 | 0 |

* Ứng viên mới vẫn mang trạng thái gợi ý. Chưa đưa vào huấn luyện cho tới khi được rà nhãn qua workflow của dự án.

## Giới hạn cần ghi trong báo cáo đồ án

- Nhãn trong hàng đợi là gợi ý để tìm kiếm dữ liệu, không phải nhãn chuẩn đã xác nhận. Vì vậy không cộng các ứng viên này vào quy mô train và không dùng để tuyên bố tăng độ chính xác.
- Bộ test V6 hiện tại nhỏ, lặp lại giữa các vòng phát triển và có rất ít mẫu mỗi ngành. Cần tập test độc lập theo KOC/thời gian sau khi duyệt thêm nhãn để kết luận về khả năng tổng quát.
- Báo cáo này chỉ lưu số liệu tổng hợp; không sao chép caption, handle hoặc thông tin hồ sơ vào tài liệu.
