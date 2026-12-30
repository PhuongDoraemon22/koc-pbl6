# Bộ minh họa clay 3D

Tạo ngày **05/11/2026** bằng công cụ tích hợp **image_gen.imagegen**, theo skill `imagegen`. Màu lavender, sage, kem và peach đồng bộ với các nhân vật hiện có. Sáu ảnh có nền trong suốt, được tạo riêng từng ảnh.

| Chủ đề | PNG gốc | WebP dùng trên web | Vị trí sử dụng |
| --- | --- | --- | --- |
| Dữ liệu AI | [datasets-v1.png](datasets-v1.png) | [datasets-v1.webp](datasets-v1.webp) | Tiêu đề Dữ liệu AI, thẻ trang chủ |
| Tìm KOC | [creators-v1.png](creators-v1.png) | [creators-v1.webp](creators-v1.webp) | Kho dữ liệu KOC, Khám phá KOC, thẻ trang chủ |
| Chiến dịch | [campaigns-v1.png](campaigns-v1.png) | [campaigns-v1.webp](campaigns-v1.webp) | Kệ chiến dịch, thẻ trang chủ |
| Phân tích | [reports-v1.png](reports-v1.png) | [reports-v1.webp](reports-v1.webp) | Kết quả và báo cáo Marketing, thẻ trang chủ |
| Nội dung | [content-v1.png](content-v1.png) | [content-v1.webp](content-v1.webp) | Nội dung Marketing, thẻ trang chủ |
| Làm việc nhóm | [teamwork-v1.png](teamwork-v1.png) | [teamwork-v1.webp](teamwork-v1.webp) | Nhân sự, Hợp tác Marketing, thẻ trang chủ |

Toàn bộ file cuối nằm tại `apps/web/static/images/clay-scenes/` trong workspace. [prompts-v1.json](prompts-v1.json) lưu prompt đầy đủ của từng ảnh, tên file và đường dẫn nguồn do công cụ tạo. Bản PNG được sao chép nguyên vẹn; WebP thu nhỏ về 512 × 512 px bằng Lanczos, chất lượng 88 và giữ kênh alpha. Trình duyệt ưu tiên WebP, dùng PNG dự phòng qua `<picture>`. Thẻ trang chủ tải ảnh theo cuộn; ảnh tiêu đề tải khi mở trang tương ứng.

Ảnh dùng trang trí, có `alt=""` và `aria-hidden="true"`. Đây không phải ảnh KOC thật, biểu đồ từ số liệu, dữ liệu huấn luyện hoặc kết quả dự đoán. Không gọi dịch vụ tạo ảnh khi người dùng mở web. Thành phần dùng chung: `static/js/clay-illustrations.js`, `templates/shared/clay_illustration.html` và `static/css/clay-illustrations.css`.

Bố trí cập nhật ngày **06/11/2026**: tiêu đề có cột chữ và thao tác riêng, minh họa ở bên phải với nền chuyển màu theo cảnh và bóng đỡ nhẹ. Trên màn hình nhỏ, nút chuyển xuống một hàng riêng để ảnh không chèn vào chữ. Sáu thẻ trang chủ có vùng ảnh cao bằng nhau, ảnh căn giữa và số thứ tự ở góc trên. Thuộc tính `data-clay-scene` chọn sắc nền; CSS chỉ tác động đến các vùng có minh họa này. File ảnh được giữ nguyên.

Thẻ ở các trang chức năng dùng nền pastel rõ hơn theo từng cảnh, nhãn tiêu đề nhỏ và vùng vòm sau ảnh để đồng bộ với các khung chào hiện có. Trang Nội dung, KOC, Hợp tác, Kết quả và Nhân sự có thêm mô tả ngắn. Điều chỉnh này chỉ áp dụng cho `.clay-illustrated-heading`; thẻ chứa hình ở trang chủ các vai trò được giữ nguyên.
