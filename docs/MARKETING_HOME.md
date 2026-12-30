# Không gian của tôi: Marketing

Đối chiếu `P.mhome` bản v7 và hộp việc/cảnh báo bản v14-v15 trong HTML gốc. Đây là màn sau đăng nhập, không thay đổi trang chủ công khai hay shell của ba vai trò khác.

## Hình ảnh và góc cảm hứng

Giữ bộ nhận diện gốc: nền pastel, thanh điều hướng tím, font Be Vietnam Pro/Bricolage Grotesque, viền đậm và bóng lệch. Phần chào đón gọn hơn, có collage trên desktop, lời chào cá nhân và bốn nhịp làm việc. Mobile ưu tiên việc cần làm và hình ảnh trên kệ.

Thứ tự trang: **Việc cần làm / Sắp tới → Cảnh báo có việc cần xử lý → Kệ chiến dịch → Hành trình & nhiệm vụ / Hiệu quả & hoạt động (mở khi cần) → Góc cảm hứng**. XP, các chặng và số liệu vẫn giữ nguyên nguồn, chỉ thu gọn để giảm độ dài màn hình. Các khối giữ trạng thái mở khi cập nhật hộp việc/cảnh báo và khi tải lại, lưu theo tài khoản trên trình duyệt hiện tại. Hai khối việc/lịch có khung giấy cùng component gốc.

Kệ trên trang cá nhân hiển thị tối đa 6 chiến dịch từ kết quả home và danh sách gần đây người dùng phụ trách; loại trùng ID. Kệ toàn danh mục tại `#/campaigns` dùng API phân trang 12 chiến dịch với tìm kiếm/lọc thật. Bìa dựng bằng HTML/CSS từ tên chiến dịch, năm bắt đầu và bộ tranh minh họa riêng trong [`campaign-covers/`](../apps/web/static/images/campaign-covers/README.md); không phải hình sản phẩm hoặc nội dung đã thực hiện. Bấm bìa để mở đúng workflow chiến dịch; sửa và nhân bản vẫn dùng thao tác hiện có.

Kệ có tường hắt sáng, thanh đỡ liền theo hàng, mặt vát, bóng đổ mềm và gáy bìa. Bố cục tự xếp 4–5 bìa mỗi hàng trên desktop, giảm còn 2 bìa trên mobile; kệ cá nhân dùng 3 bìa trên desktop. Khi đổi kích thước, giữ nguyên phần tử và vị trí focus bàn phím. `campaign-shelf.css` chỉ áp dụng cho kệ, hỗ trợ ba sắc thái và giảm chuyển động; không đổi bộ màu/component chung.

Bộ tranh có **16 ảnh riêng** và bốn kiểu chữ bìa (cổ điển, thơ, tạp chí, hiện đại), tự giảm cỡ với tên dài. `campaign-cover-art.js` ưu tiên ảnh chưa dùng, lưu ghép ảnh theo doanh nghiệp trên trình duyệt để giữ bìa qua tìm/lọc/phân trang/tải lại và giữa hai kệ. Mỗi chiến dịch có ảnh riêng trong phạm vi bộ 16 mẫu; với danh mục lớn hơn vẫn tránh trùng giữa 12 bìa đang xem. Thiết lập chỉ là trang trí local, không phát sinh API tạo ảnh hoặc sửa dữ liệu chiến dịch; chi tiết giới hạn và prompt ở README của bộ tranh.

**Góc cảm hứng** có ảnh hậu trường, chân dung và video moodboard 6 giây. Bấm vào thẻ để xem ảnh/video và gợi ý sáng tạo, sao chép gợi ý hoặc mở form tạo chiến dịch. Có lọc ảnh/video/đã ghim, ghim cá nhân và thu gọn; lựa chọn ghim/thu gọn được lưu theo tài khoản trên trình duyệt hiện tại. Đây là bộ sưu tập biên tập cố định, không phải gợi ý AI hay dữ liệu chiến dịch.

Ảnh và video phục vụ từ file local, có nguồn ở `PHOTO_CREDITS.md`. Video chỉ xuất hiện trong hộp xem trước, không tự phát, không tải trước khi xem và dừng khi đóng/chuyển trang/ẩn tab. Chuyển động hover tắt theo `prefers-reduced-motion`. `marketing-inspiration.css` chỉ bổ sung các thành phần này, không thay biến màu hoặc các component dùng chung.

`marketing_design_qa` kiểm tra nhận diện so với prototype, sáu kích thước màn hình, bố cục việc trước cảm hứng, kệ và các cách xem, tìm kiếm/lọc/phân trang, 23 công cụ với tìm không dấu và giữ ngữ cảnh chiến dịch, tải ảnh, phát/dừng video, bàn phím, lọc/ghim/thu gọn, sao chép và ba sắc thái. Chỉ chạy trên dữ liệu fixture và PostgreSQL trong RAM.

## Chạy trên Supabase

Nếu đã chạy `007` và `008`, chỉ chạy [009_marketing_home.sql](../database/supabase/009_marketing_home.sql) trong SQL Editor rồi tải lại `/app#/overview`. Không chạy lại seed, không chạy lại `006` sau `008`. Migration `009` có thể chạy lại, chỉ tạo hàm đọc dữ liệu; không nạp KOC, số liệu hay dữ liệu AI. Chưa tự áp dụng lên dự án thật.

## Đối chiếu nội dung

| Nội dung gốc | Web hiện tại |
| --- | --- |
| Lời chào theo giờ, ngày, bốn tâm trạng | Có; giờ/ngày Việt Nam, nhịp Bùng nổ/Nhẹ nhàng/Tập trung/Sáng tạo đổi màu và lời nhắn. Lưu riêng từng tài khoản trên trình duyệt này |
| Kốc nhắn bạn | Nhắc một chặng chưa xong; có trạng thái chưa tạo chiến dịch và hoàn tất |
| Cấp độ, XP, thanh tiến độ | Tính từ các bản ghi thật của người phụ trách; có cách tính điểm, năm cấp độ và trạng thái đạt cấp cao nhất |
| Nhiệm vụ hôm nay | Ký hợp đồng, tuân thủ, chốt giá, mốc triển khai, nhập số liệu có nguồn; số hoàn thành/tổng và mở chiến dịch còn việc tương ứng |
| Ý tưởng hôm nay, đổi ý tưởng | Thư viện gợi ý sáng tạo viết sẵn, đổi ngay tại trang; không gọi AI |
| Hộp việc cần làm | Công việc được giao, điều kiện, rủi ro, bài cần xử lý, hồ sơ chờ duyệt/SLA, phản hồi ngân sách chưa đọc; lọc tất cả/quá hạn/7 ngày và mở rộng danh sách |
| Lượt xem, ER, ROAS, CPM | Tính từ bản đo có nguồn; thiếu dữ liệu hoặc mẫu số bằng 0 thì không giả chỉ số |
| Biểu đồ lượt xem | Tối đa tám chiến dịch theo lượt xem, tên/kỳ đo/link kết quả; số tổng vẫn tính toàn bộ |
| Sắp tới | Tám mốc gần nhất trong 14 ngày, kèm tổng số mốc và liên kết lịch; gồm công việc được giao |
| Gần đây bạn đã | Sáu hoạt động có actor là chính tài khoản đang đăng nhập |
| Tiếp tục chiến dịch | Ba chiến dịch đang làm, sắp theo thời điểm cập nhật; thống kê toàn bộ chiến dịch cá nhân |
| Cảnh báo chủ động | Dữ liệu thật từ `007`; giới hạn theo chiến dịch cá nhân/việc được giao; ẩn một ngày và khôi phục trên server |
| Cập nhật/hộp thư | Thông báo cá nhân, theo role và thông báo nền tảng; đọc theo receipt của từng người, số chưa đọc tính trên toàn bộ |

## Phạm vi và số liệu

- API `GET /api/v1/studio/home` dùng JWT người gọi. SQL tự kiểm tra lại tài khoản Marketing còn hoạt động trong doanh nghiệp đang hoạt động; ba vai trò khác không dùng API này.
- KPI, cấp độ, biểu đồ, nhiệm vụ tính theo **chiến dịch mình phụ trách**. Công việc/điều kiện/rủi ro được giao trực tiếp vẫn xuất hiện dù người phụ trách chiến dịch là đồng nghiệp. Không lộ dữ liệu tenant khác.
- Số tổng được tính trong PostgreSQL trước khi giới hạn danh sách hiển thị; không đếm 12 chiến dịch gần đây thành toàn bộ công việc.
- Mỗi chiến dịch lấy bản đo có nguồn, kỳ đo hợp lệ và không ở tương lai; ưu tiên ngày kết thúc kỳ đo gần nhất, rồi lần nhập mới nhất. Không cộng các snapshot trùng lặp, không cộng thêm số liệu KOC vào tổng chiến dịch lần nữa.
- ER = tổng tương tác / tổng lượt xem. ROAS chỉ tính các bản đo có cả doanh thu và chi phí; CPM chỉ dùng bản đo có chi phí và lượt xem tương ứng. Không thay doanh thu/chi phí còn thiếu bằng 0. Các kỳ đo có thể khác nhau, không gọi đây là báo cáo ngày/tuần.
- XP là chỉ báo tiến độ từ trạng thái bản ghi hiện có, không phải điểm năng lực hay hệ thống thưởng chống gian lận. Không lưu XP vào dữ liệu huấn luyện.
- Chưa có KOC thì nhiệm vụ KOC hiển thị `Chưa có`, không tạo hồ sơ thay thế. Chưa có bản đo thì hiển thị `Chưa có`, không đưa KPI kế hoạch vào kết quả thực tế.

## Kiểm thử

`test_marketing_home.py` kiểm tra quyền API, thông báo lỗi migration/network và chạy hợp đồng SQL trong `home_postgres.mjs` bằng PostgreSQL tạm. Bao gồm hơn 12 chiến dịch, tách chủ chiến dịch/tenant, việc được giao, bản đo nhập lại, thiếu nguồn, kỳ tương lai, mẫu số và tài khoản/doanh nghiệp bị khóa.

`python -m apps.backend.scripts.operations_qa` kiểm tra trình duyệt qua FastAPI và SQL thật trong RAM: dashboard có/chưa có số liệu, chọn nhịp giữ sau tải lại, đổi ý tưởng, lọc công việc, ẩn/khôi phục cảnh báo, màn 1440/390/320 và các luồng bốn vai trò. Ảnh: `test-results/operations-marketing-home-*.png`. Không ghi fixture vào Supabase thật.
