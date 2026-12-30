# Tranh bìa chiến dịch

Tạo ngày **28/10/2026** bằng công cụ tích hợp **image_gen.imagegen**, theo skill `imagegen`. Đây là tranh cảm hứng cho kệ Marketing, không phải ảnh sản phẩm, ảnh KOC hay kết quả của chiến dịch thật. Không dùng các ảnh này trong hồ sơ KOC hoặc dữ liệu train.

Các file cuối được lưu trong workspace:

- `E:/pbl6/apps/web/static/images/campaign-covers/garden-v1.jpg` — vườn hoa, lá xanh và ánh sáng ấm; nền cho chữ sáng.
- `E:/pbl6/apps/web/static/images/campaign-covers/atelier-v1.jpg` — kiến trúc giấy lavender/mint/peach; nền cho chữ tối.
- `E:/pbl6/apps/web/static/images/campaign-covers/ribbon-v1.jpg` — dải lụa và thủy tinh trên nền mực tím; nền cho chữ sáng.
- `E:/pbl6/apps/web/static/images/campaign-covers/stilllife-v1.jpg` — bình thủy tinh, hoa và nắng; nền cho chữ tối.
- `E:/pbl6/apps/web/static/images/campaign-covers/terrace-v1.jpg` — sân vườn Địa Trung Hải lúc hoàng hôn; chữ sáng, kiểu cổ điển.
- `E:/pbl6/apps/web/static/images/campaign-covers/tide-v1.jpg` — vỏ sò và thủy tinh bên biển pastel; chữ tối, kiểu thơ.
- `E:/pbl6/apps/web/static/images/campaign-covers/nocturne-v1.jpg` — hồ hoa súng dưới trăng; chữ sáng, kiểu cổ điển.
- `E:/pbl6/apps/web/static/images/campaign-covers/orchard-v1.jpg` — cam, hoa trắng và vải lavender; chữ tối, kiểu tạp chí.
- `E:/pbl6/apps/web/static/images/campaign-covers/paperbloom-v1.jpg` — hoa giấy peach/lavender trên nền vàng kem; chữ tối, kiểu tạp chí.
- `E:/pbl6/apps/web/static/images/campaign-covers/mobile-v1.jpg` — điêu khắc treo bằng thủy tinh pastel; chữ tối, kiểu hiện đại.
- `E:/pbl6/apps/web/static/images/campaign-covers/dune-v1.jpg` — vòm kiến trúc peach/mint giữa đồi cát; chữ tối, kiểu thơ.
- `E:/pbl6/apps/web/static/images/campaign-covers/aurora-v1.jpg` — lụa trong mờ mint/lavender trên nền tím; chữ sáng, kiểu hiện đại.
- `E:/pbl6/apps/web/static/images/campaign-covers/mosaic-v1.jpg` — collage giấy xé thành phong cảnh; chữ tối, kiểu hiện đại.
- `E:/pbl6/apps/web/static/images/campaign-covers/meadow-v1.jpg` — đồng hoa trong chiều tím; chữ sáng, kiểu thơ.
- `E:/pbl6/apps/web/static/images/campaign-covers/coral-v1.jpg` — vườn san hô peach/lilac dưới biển; chữ sáng, kiểu tạp chí.
- `E:/pbl6/apps/web/static/images/campaign-covers/prism-v1.jpg` — tĩnh vật thủy tinh khúc xạ và giấy mint; chữ tối, kiểu hiện đại.

Prompt đầy đủ của bốn ảnh ban đầu được giữ nguyên trong [prompts.json](prompts.json); 12 ảnh bổ sung ngày 28/10/2026 trong [prompts-expansion-v1.json](prompts-expansion-v1.json). Tất cả đều tạo bằng **built-in image_gen.imagegen**, không dùng CLI/API key. Không sao chép bìa, logo hoặc tài nguyên hình ảnh từ Shopify. Tên chiến dịch/năm/thương hiệu được dựng bằng HTML, không nằm trong ảnh, nên vẫn đọc từ dữ liệu hiện có và tìm kiếm/escape bình thường. Chữ bìa có bốn kiểu bố trí, dùng Bricolage Grotesque cùng Times New Roman/Georgia có sẵn; ưu tiên Times New Roman cho dấu tiếng Việt. Font/component của phần ứng dụng còn lại giữ nguyên.

Ảnh gốc PNG do built-in tool lưu tại thư mục `C:/Users/bichu/.codex/generated_images/01a17adc-b103-7a03-ba58-41e89b47b6f6/`; có bản sao làm việc ở `.local/shelf-cover-originals/`. Bản phục vụ web là JPEG chất lượng 88, giữ nguyên nội dung và kích thước, chỉ chuyển định dạng; ảnh dùng lazy loading. Web không cần gọi API tạo ảnh khi mở kệ. Không tự thay file đã có nếu tạo phiên bản mới.

`campaign-cover-art.js` phân ảnh từ bộ 16 mẫu, ưu tiên ảnh chưa dùng thay cho phép chia dư ID gây trùng. Ghép ảnh được lưu theo ID doanh nghiệp trên trình duyệt hiện tại, chỉ lưu ID chiến dịch và mã tranh, không lưu tên/brief/KOC. Trong phạm vi 16 chiến dịch đã ghép, mỗi chiến dịch có một ảnh riêng và giữ nguyên khi lọc, đổi trang, đổi tên, đi giữa trang cá nhân/danh mục hoặc tải lại. Nếu danh mục vượt bộ ảnh, ảnh có thể được dùng lại giữa các trang nhưng 12 bìa đang trưng bày vẫn không trùng; đây không phải dịch vụ tạo ảnh tự động cho số lượng vô hạn. Xóa dữ liệu trình duyệt hoặc đổi thiết bị có thể phân lại ảnh. Không ghi thiết lập trang trí này vào dữ liệu nghiệp vụ hoặc dữ liệu train.
