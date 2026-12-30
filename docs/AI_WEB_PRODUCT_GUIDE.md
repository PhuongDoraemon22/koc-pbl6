# Dùng AI trên web — cập nhật 30/12/2026

Web đang chạy tại `http://127.0.0.1:8000/app`. Đăng nhập bằng tài khoản của vai trò tương ứng. Nếu đang mở bản cũ, tải lại trang bằng **Ctrl+F5**.

## Marketing: từ tìm KOC đến bản nháp nội dung

1. Chọn chiến dịch rồi mở **Khám phá KOC**. Khung **AI gợi ý KOC** mở sẵn ở đầu trang.
2. Sửa brief, ngành hàng, nền tảng và giới hạn phí nếu cần, rồi bấm **Gợi ý KOC phù hợp**. Kết quả có lý do đề xuất và bằng chứng nguồn. Phí chưa có được ghi rõ **Cần hỏi báo giá**; nếu đặt trần phí thì hồ sơ chưa có phí không được coi là đáp ứng trần.
   Nếu chiến dịch gắn thương hiệu, nút **Gợi ý theo lịch sử thương hiệu** còn hiện KOC từng được chọn. Lượt chọn cũ chỉ để tham khảo; kết quả theo KOC có nguồn khai báo và kỳ đo hợp lệ mới tác động thứ tự. Nguồn do người dùng ghi nhận, chưa được xác minh độc lập.
3. Bấm **Xem hồ sơ & phân tích** để vào ngay tab **Phân tích AI**. Trở lại danh sách, chọn KOC và xác nhận thêm vào shortlist của chiến dịch mình quản lý.
4. Mở **Nội dung → Bài đăng**. Khung **AI viết nội dung & kịch bản** mở sẵn; chọn caption hoặc **Shotlist video**, nền tảng, giọng văn, đối tượng và yêu cầu cụ thể. Với Shotlist, có thể chọn một KOC trong shortlist của chiến dịch.
5. Bấm tạo bản nháp. Model chạy trên máy; thời gian thay đổi theo độ dài và tải máy. Máy chỉ xử lý một yêu cầu viết cùng lúc.
6. Với Shotlist, kiểm tra ba cảnh, trường quay và tổng thời lượng. Có thể sửa toàn văn; nếu Shotlist hợp lệ, dùng **Viết lại cảnh này** để thay riêng một cảnh mà giữ thời lượng cảnh. Link bài công khai của KOC được hiển thị làm căn cứ tham khảo. Có thể tải file `.txt`.
7. Dùng **Kiểm tra nội dung này** để rà nội dung đã sửa, rồi bấm dùng bản nháp và xác nhận lưu. Đây là lưu bản nháp trong hệ thống, chưa đăng ra mạng xã hội.

Kịch bản kiểm tra người dùng từng bước và ảnh nên chụp nằm ở [Khám phá KOC → Shotlist](AI_SHOTLIST_USER_TEST_20261230.md).

Nếu rời trang khi chưa lưu, hệ thống hỏi để giữ bản nháp. Lỗi API giữ nội dung đang sửa. Nút lưu chỉ xuất hiện khi tài khoản có quyền quản lý nội dung chiến dịch.

## Bản đồ và số liệu KOC

**Khám phá KOC → Bản đồ giá và tương tác** xuất hiện trước danh mục. Chọn trục phí hoặc người theo dõi; khi thiếu báo giá, bản đồ dùng người theo dõi–ER và giải thích ngay. KOC thiếu chỉ số không bị đặt ở tọa độ 0. Bấm bong bóng hoặc dùng Tab/Enter để mở hồ sơ; có danh sách tương đương cho bàn phím.

Sau khi gợi ý AI, bấm **Xem bản đồ các KOC này** để so sánh đúng nhóm vừa gợi ý; có thể đổi về danh mục đang xem. Hồ sơ có **Số liệu bài viết đã ghi nhận**, số bài có mỗi chỉ số và ngày đo. ER công khai gồm thích, bình luận, chia sẻ trên lượt xem; ER trong chi tiết SRS có thêm lưu là một chỉ số riêng. Chỉ số công khai không là dự báo chiến dịch. Phần **Lịch sử người theo dõi** đọc tối đa 24 snapshot có ngày đo và liên kết nguồn từ Supabase; các snapshot chỉ để tham khảo, chỉ để tham khảo, không tham gia phân tích nội dung.

**Gợi ý bộ lọc từ brief** dựa trên cụm từ tiếng Việt được nêu rõ và hiện lại cụm từ làm căn cứ. Chỉ tự điền khi có đúng một ngành hoặc nền tảng rõ ràng; nhiều lựa chọn hay câu chữ mơ hồ cần người dùng chọn. Ngân sách và phí KOC vẫn là trường riêng.

## Gợi ý chiến dịch và ô nhập số

1. Mở chiến dịch → **Bảng điều khiển → AI hỗ trợ chiến dịch → Gợi ý KOC & phương án**.
2. Sửa brief, nền tảng, ngân sách thuê KOC, số KOC và giới hạn tỷ trọng phí; bấm **Gợi ý phương án**.
3. So sánh các nhóm khác nhau theo nội dung/cơ cấu/chi phí đã có. Có thể có ít hơn ba nhóm nếu dữ liệu không đủ. Khi chưa có báo giá, tổng phí để trống và nhóm dùng để hỏi giá, không coi là miễn phí.
4. Chọn nhóm → **Thêm đội hình vào shortlist**, xem form và xác nhận. Nhóm đã có trong shortlist được thông báo, không thêm trùng.
5. **Dùng làm bản nháp phương án** → sửa ngân sách/cơ cấu/nguồn giả định → **Lưu phương án**. Nhóm chưa có giá vẫn giữ các ô phí trống; ngân sách không phải giá chốt. Chọn gửi duyệt là thao tác riêng của người có quyền.

Ô số tự có dấu chấm ngăn cách hàng nghìn, dấu phẩy cho phần thập phân. Các ô tiền có nút chọn nhanh như **1 triệu**, **5 triệu**, **10 triệu**, **20 triệu** và dòng tiền đồng tương đương. Ô theo đơn vị triệu vẫn lưu đúng đơn vị triệu; số điện thoại/CCCD/mã tài khoản không bị chèn dấu tiền.

## Các vai trò khác

- **Quản lý Marketing:** mở hồ sơ chiến dịch để xem tóm tắt AI, bằng chứng, câu hỏi và rủi ro trước khi tự quyết định; xem kết quả, bằng chứng và các điểm cần người phụ trách xử lý.
- **Quản trị doanh nghiệp:** xem hồ sơ/kết quả, tóm tắt và theo dõi AI trong doanh nghiệp; không quản trị model toàn hệ thống.
- **Admin hệ thống:** kiểm tra nguồn KOC, rà nhãn và duyệt dữ liệu. Quyền duyệt vẫn thuộc Admin hệ thống.

Tóm tắt hồ sơ/thương lượng/kết quả dùng template theo bản ghi được cấp quyền. AI viết nội dung dùng LLM riêng; AI không tự đổi quyền truy cập hoặc duyệt trạng thái nghiệp vụ.

## Cài AI viết nội dung trên máy Windows khác

Weights và runtime lớn nằm ngoài Git. Chạy một lần tại thư mục dự án:

```powershell
.venv\Scripts\python.exe -m apps.backend.scripts.prepare_content_writer
```

Lệnh tải weights công khai khoảng 2,50 GB và runtime chính thức, kiểm SHA-256 rồi cài vào `data/models/writer/local`. Không gửi tài khoản Supabase hoặc API key cho model. Hiện installer phục vụ Windows x64 CPU. Khởi động lại web sau khi cài:

```powershell
.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000
```

Model là **Qwen3-4B-Instruct-2507**, bản GGUF **Q4_K_M**, chạy bằng **llama.cpp b13708**. Đây là model pretrained, dự án chưa fine-tune LLM. Hai model phân loại ngành/cảm xúc mới là các model đã fine-tune trên Colab T4. Xem [báo cáo huấn luyện](AI_EXPERIMENT_REPORT.md).

## Đã kiểm và giới hạn còn lại

- Luồng thật Supabase demo: gợi ý KOC → phân tích → xác nhận shortlist; tạo caption và kịch bản → sửa → kiểm → xác nhận lưu. Không tự đăng nội dung hoặc bịa kết quả chiến dịch.
- Trình duyệt cả bốn vai trò ở 1440/390 px; bản đồ → hồ sơ, brief → bộ lọc gợi ý, gợi ý chiến dịch → shortlist → lưu phương án và ô số đã kiểm. 790 kiểm thử backend/AI qua.
- CatBoost viral momentum là pilot xếp hạng đà tăng lượt xem 18–30 giờ, chỉ chạy khi bài có đủ snapshot nguồn. Nó không dự báo final views/đơn/doanh thu/ROAS; nếu shortlist thiếu bài hợp lệ, web giải thích trạng thái và không sinh điểm.
- LLM vẫn có thể suy diễn; cảnh báo kiểm nguồn không bảo đảm phát hiện mọi sai lệch. Cần người dùng rà soát bản nháp.
- Dự báo hiệu quả và ranker học từ outcome chưa đủ dữ liệu để nghiệm thu. Xem [trạng thái bàn giao](AI_DELIVERY_STATUS.md); không coi mọi mục SRS đã xong.
