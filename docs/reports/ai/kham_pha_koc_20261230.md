# Khám phá KOC · Đối chiếu giao diện v16 và kết quả thực nghiệm

Ngày kiểm kê 30/12/2026. Các số liệu danh mục dưới đây được đọc lại từ Supabase bằng quyền Marketing. Mục tiêu của luồng là giúp người làm Marketing tìm kênh phù hợp với brief, xem các bài làm căn cứ và chọn người để liên hệ.

## Dữ liệu đang dùng trên web

| Chỉ tiêu | Trước đợt bổ sung 29/12 | Kiểm kê 30/12, trước đợt bổ sung hiện tại |
| --- | ---: | ---: |
| Hồ sơ ngoài dữ liệu demo | 366 | 373 |
| Hồ sơ tính được ER công khai | 366 | 373 |
| Bài đã quan sát trong lịch sử, cộng theo kênh | 2.143 | 2.310 |
| Hồ sơ đủ 10 bài tính ER trong 90 ngày | 26 | 35 |
| Hồ sơ có đúng một bài trong mẫu tính ER | 312 | 307 |
| Tổng số bài dùng tính ER, tối đa 20 bài mỗi kênh | 932 | 1.094 |

Hai ngày có 164 bản đo đã nhập, tương ứng mức tăng ròng 151 bài phân biệt. Một bài có thể được đo nhiều lần. Riêng ngày 30/12 đã kiểm tra 137 URL ứng viên. Có 115 bài khớp kênh, còn trong 90 ngày và có bộ đếm. Sau khi đọc nội dung, 82 bản đo của 5 kênh được nhập, gồm 4 hồ sơ mới và 1 hồ sơ đã có. Ví dụ, các bài thi đấu bóng đá được giữ ngoài lô giày dép. Quy trình lưu URL TikTok gốc, ID kênh, ID bài, thời điểm đăng, thời điểm đo, lượt xem, thích, bình luận, chia sẻ và lưu. Cờ `exclude_from_ai_training` tách dữ liệu hiển thị khỏi snapshot nhãn đã duyệt.

Lô bổ sung sau lần kiểm kê trên gồm 16 bài TikTok công khai của ba nhà sáng tạo tại Việt Nam: Châu Lười Makeup (@chouchinchan), Nghĩa | một lít son (@nghiamotlitson) và Nguyễn Ngọc Xuân Nhi (@xuannhilamgido). Mỗi bài được đối chiếu ID tác giả, ID bài, URL canonical, ngày đăng và bộ đếm công khai trước khi nhập. Ba hồ sơ làm tổng số tăng lên 373 và lịch sử bài lên 2.310; cả ba vẫn dưới ngưỡng 10 bài nên số hồ sơ đủ 10 bài giữ ở 35. Các bài mới có `exclude_from_ai_training=true` vì chưa được duyệt nhãn từng bài; chúng bổ sung số đo hiển thị/ER, không được tính vào kết quả huấn luyện ngành. Đây là hồ sơ nhà sáng tạo có dữ liệu công khai, không khẳng định cả ba là KOC đã được xác minh độc lập.

### Kiểm kê sau lô bổ sung ngày 30/12

Lúc 11:49 UTC, API Marketing trả về 380 hồ sơ, cả 380 có ER công khai. Tổng số bài trong lịch sử theo hồ sơ là 2.328; 1.112 bài nằm trong mẫu ER hiện tại; 36 hồ sơ có ít nhất 10 bài trong cửa sổ 90 ngày, 314 hồ sơ chỉ có một bài trong mẫu, và 344 hồ sơ đang dùng `history_fallback`. Đây là số đo tại thời điểm kiểm kê, không phải bảo đảm mọi hồ sơ có dữ liệu gần đây.

Đã nhập thêm bảy hồ sơ và bảy bài có URL TikTok, ngày đăng cùng lượt xem, thích, bình luận, chia sẻ và lưu. Các số ER bên dưới được tính từ một bài mỗi hồ sơ; do đó đều là số đo sơ bộ, không phải trung vị ổn định của nhiều bài.

| Hồ sơ | Ngành chính | Người theo dõi ghi nhận | ER công khai | AF | Số tham chiếu AF | PP / CES / PF / Fit |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [@manhlinhmx](https://www.tiktok.com/@manhlinhmx/video/7719080747629366548) | Phương tiện cơ giới | 357.900 | 1,427% | 62,5 | 4 | Chưa đủ dữ liệu |
| [@kienthanhle90](https://www.tiktok.com/@kienthanhle90/video/7667800050348641556) | Sức khỏe | 8.900.000 | 0,147% | 25,0 | 2 | Chưa đủ dữ liệu |
| [@reviewxaloo](https://www.tiktok.com/@reviewxaloo/video/7697943628844387600) | Tạp hóa | 606.900 | 3,160% | 16,7 | 3 | Chưa đủ dữ liệu |
| [@ngocdiem_2003](https://www.tiktok.com/@ngocdiem_2003/video/7618256521427717396) | Phụ kiện | 2.400.000 | 1,517% | 25,0 | 2 | Chưa đủ dữ liệu |
| [@sithanh](https://www.tiktok.com/@sithanh/video/7653451580141751572) | Chăm sóc cá nhân | 1.300.000 | 3,468% | 75,0 | 2 | Chưa đủ dữ liệu |
| [@saigonspringroll](https://www.tiktok.com/@saigonspringroll/video/7669320272524086541) | Tạp hóa | 2.200.000 | 7,142% | 50,0 | 3 | Chưa đủ dữ liệu |
| [@anhsonn_fitness](https://www.tiktok.com/@anhsonn_fitness/video/7722796897458556168) | Thể thao | 902.900 | 2,792% | 16,7 | 3 | Chưa đủ dữ liệu |

Sáu trong bảy tài khoản thuộc bậc từ 500.000 người theo dõi trở lên. Đây là nhà sáng tạo quy mô lớn, có thể gồm KOL; dữ liệu không chứng minh họ là KOC vi mô. Không nên ghi họ thành “KOC đã xác minh”. Cả bảy bản ghi đều có cờ `source_verification=unverified_third_party` và `exclude_from_ai_training=true`: URL và số đếm được lưu qua bộ nhập dữ liệu public-web của ứng dụng nhưng chưa có xác minh độc lập, và chưa được dùng làm nhãn train. Mỗi hồ sơ mới có một bài nên hệ thống gắn `history_fallback`; AF hiện có ở sáu ngành/bậc tương ứng, còn nhóm Phương tiện cơ giới từ 500.000 người theo dõi vẫn thiếu hồ sơ đối chiếu thứ hai. Chi tiết kiểm tra nằm trong [báo cáo JSON](../../../data/reports/public-metric-final-verification-20261230.json).

| Ngành trong danh mục | Hồ sơ | Hồ sơ đủ 10 bài tính ER trong 90 ngày |
| --- | ---: | ---: |
| Chăm sóc cá nhân | 24 | 3 |
| Dành cho bé | 22 | 2 |
| Đồ chơi | 7 | 2 |
| Giày dép | 22 | 1 |
| May mặc | 20 | 3 |
| Mỹ phẩm | 24 | 7 |
| Nhà bếp | 21 | 5 |
| Nhà cửa | 20 | 2 |
| Phụ kiện | 25 | 3 |
| Phương tiện cơ giới | 16 | 1 |
| Quần áo nam | 33 | 3 |
| Quần áo trẻ em | 12 | 2 |
| Sức khỏe | 23 | 2 |
| Tạp hóa | 18 | 1 |
| Thể thao | 16 | 1 |
| Thiết bị điện tử | 19 | 4 |
| Thiết bị gia dụng | 28 | 3 |
| Thời trang nữ | 27 | 6 |
| Túi | 20 | 1 |

Một hồ sơ có thể mang nhiều ngành. Cột cuối đếm bài của toàn kênh. Ví dụ Thảo Sa có 12 bài trong mẫu, gồm 4 bài về túi. Dữ liệu ngành của hồ sơ nhiều chủ đề có thể cần rà soát. AnhEm TV hiện có cả nhãn “Phương tiện cơ giới” cũ và “Thiết bị điện tử”. Khi chọn KOC nên mở caption mà AI trích dẫn.

Ba ví dụ có thể mở để đối chiếu ngành và tác giả là bài về túi đeo vai của Thảo Sa, bài giày nam của Chung Chờ và bài snack của tôm hít. Bộ đếm trên nền tảng tiếp tục thay đổi sau ngày đo. [Bài gốc về túi](https://www.tiktok.com/@thaosa1992/video/7724611460147531029) · [Bài gốc về giày](https://www.tiktok.com/@chungbasicc/video/7724644927480564998) · [Bài gốc về snack](https://www.tiktok.com/@tomhit_/video/7722859132289682709).

## Đối chiếu các thao tác với mẫu v16

| Thao tác trong Khám phá | Dữ liệu và cách dùng |
| --- | --- |
| Tìm từ brief | Cụm từ trong brief tiếng Việt gợi ý ngành. Người dùng có thể chọn ngành cụ thể và bật điều kiện 10 bài. E5 so sánh brief với tối đa 20 caption có nguồn của mỗi KOC và lấy trung bình ba điểm cao nhất hiện có. Kết quả ghi số bài, đường dẫn và nhóm mở rộng ngoài ngành. |
| Mở bản đồ | Biểu đồ bong bóng trong mẫu thể hiện phí và ER. Web có thêm trục người theo dõi và lượt xem trung bình mỗi bài. Người dùng có thể chuyển từ toàn danh mục đang lọc sang nhóm vừa được gợi ý. |
| So sánh | Chọn tối đa ba KOC. Bảng hiển thị đơn vị gốc và số bài. Radar chuẩn hóa từng trục theo giá trị lớn nhất trong các kênh đang so sánh. |
| Xem khán giả và nội dung | Mẫu công khai đủ để tính tương tác trên 1.000 lượt xem, phân bố giờ đăng theo giờ Việt Nam và lượt xem mỗi bài. Bảng bằng chứng ghi ngày đăng, ngày đo và liên kết gốc. |
| Tìm kênh tương tự | Mô hình so sánh tối đa ba caption có nguồn gần nhất của mỗi kênh. Kết quả cho phép mở bài minh họa và so sánh các kênh ngay từ hồ sơ. |
| Ước lượng chi phí để liên hệ | Nhập CPM mục tiêu. Trần phí giả định cho một bài bằng lượt xem trung bình đã đo nhân CPM mục tiêu rồi chia 1.000. Báo giá thực tế được ghi nhận trong luồng thương lượng. |

**Ví dụ kiểm tra trên web.** Với brief đánh giá điện thoại, bật điều kiện 10 bài và để trống ngành, ba thẻ đầu hiển thị AnhEm TV, Vật Vờ Studio và Chí | Mê Tech. Hồ sơ AnhEm TV có 19 bài, ER công khai 4,668%, tổng 1.132.660 lượt xem. Với CPM mục tiêu 50.000 đồng, công cụ tính được trần phí giả định 2.980.684 đồng cho một bài. Mức hiển thị dùng giá trị trung bình trước làm tròn.

## Thuật toán tìm KOC tương tự

Bộ mã hóa cố định multilingual-e5-small tạo vector 384 chiều cho caption. Mỗi caption train có nhãn ngành tiếng Việt. Hệ thống lấy trung bình vector caption của tập train để xác định tâm, trừ tâm rồi chuẩn hóa từng vector. Một phép chiếu tuyến tính từ 384 chiều sang 19 chiều học bằng hồi quy ridge với đích one-hot và hệ số phạt L2 bằng 1. Phần học trọng số chạy 200 bước gradient. Ngày 29/12 hệ thống chạy thử trên RTX 2050 bằng OpenCL. Ngày 30/12 cùng thí nghiệm được chạy trên Google Colab với GPU Tesla T4, PyTorch 2.14.1 và CUDA 13.0. Hai lượt dùng đặc trưng E5 ONNX đã tính cục bộ để giữ đầu vào nhất quán với web. Gói gửi lên Colab chứa ma trận đặc trưng và nhãn đã duyệt. Mã nguồn và mô hình gốc có thể đối chiếu tại [bộ huấn luyện](../../../packages/ai_core/train_similar_creators.py), [hàm tính điểm](../../../packages/ai_core/similar_creators.py) và [thẻ mô hình E5](https://huggingface.co/intfloat/multilingual-e5-small).

Khi suy luận, lấy trung bình vector của tối đa ba caption mới nhất của mỗi kênh rồi chuẩn hóa. Điểm xếp hạng bằng 0,7 lần cosine trong không gian E5 cộng 0,3 lần cosine giữa hai vector sau khi chiếu. Web kiểm tra phiên bản encoder và nguồn snapshot của model ngành đang hoạt động trước khi dùng bộ trọng số. Khi điều kiện nguồn thay đổi, hệ thống có phương án dùng lại cosine E5.

## Thứ tự hồ sơ trong Khám phá KOC

Danh sách mặc định ưu tiên hồ sơ có mẫu tương tác công khai gần đây và nhiều bài hợp lệ hơn. Hệ thống xếp nhóm đủ ít nhất 10 bài trong cửa sổ 90 ngày trước, rồi xét số bài có số liệu, phạm vi quan sát, dữ liệu khán giả/phí nếu có, ER và quy mô người theo dõi để phá hòa. Các trang tiếp theo giữ cùng thứ tự trên toàn bộ danh sách đã lọc. Nếu không tải được toàn bộ danh mục, giao diện báo rõ và dùng thứ tự người theo dõi của máy chủ.

Thứ tự này chỉ phản ánh độ đầy đủ của dữ liệu quan sát. Nó không được gọi là điểm chất lượng tổng thể, không suy ra PP/CES/PF và không thay thế điểm Fit. Tại lần kiểm kê 30/12, 36/380 hồ sơ đạt ngưỡng 10 bài ER trong 90 ngày; 344/380 còn phải dùng lịch sử cũ hơn. Không có nhóm ngành mới nào được thêm chỉ để lấp danh sách: nhóm AF còn thiếu mốc so sánh thứ hai vẫn là Phương tiện cơ giới, từ 500.000 người theo dõi. Chưa tìm được một bài TikTok gốc có đủ định danh và bộ đếm để nhập thêm vào nhóm này, nên không dùng số follower/ER từ danh bạ trung gian làm số đo của dự án.

## Đánh giá và so sánh

Snapshot đã duyệt có ID `d262e52d-9eea-41a8-8ab6-0b4a602fba14`. Phép chiếu học từ 435 caption của 269 KOC thuộc 19 ngành. Danh sách ứng viên trong thí nghiệm là 269 KOC train. Có 32 KOC validation và 28 KOC test. Mỗi KOC truy vấn nằm ngoài danh sách ứng viên. Một gợi ý được tính là đúng khi hai kênh có ít nhất một nhãn ngành chung trong mẫu caption. Tập test có 28 caption chia cho 19 ngành.

| Tập đánh giá | Phương pháp | Đúng ở vị trí 1 | Tỷ lệ gợi ý cùng ngành trong top 3 | Có ít nhất một kênh cùng ngành trong top 3 |
| --- | --- | ---: | ---: | ---: |
| Validation | Cosine E5 | 21/32 · 65,63% | 45/96 · 46,88% | 24/32 · 75,00% |
| Validation | E5 + phép chiếu ngành | 25/32 · 78,13% | 78/96 · 81,25% | 31/32 · 96,88% |
| Test | Cosine E5 | 13/28 · 46,43% | 36/84 · 42,86% | 20/28 · 71,43% |
| Test | E5 + phép chiếu ngành | 22/28 · 78,57% | 64/84 · 76,19% | 24/28 · 85,71% |

Trọng số được chọn theo validation rồi giữ cố định khi đo test. Phép đo phản ánh khả năng tìm kênh cùng ngành. Số mẫu mỗi ngành còn nhỏ. Để đo hiệu quả chọn người cho một chiến dịch cần đánh giá của Marketing trên brief hoặc kết quả chiến dịch có nguồn. Bản trọng số `vi-creator-topics-v1` dùng cho web được huấn luyện trên Colab T4 và có SHA-256 `e93b579c4feadfc1b4fd450a97e2a6dd86d58e5ace962278656392ac3a0fd29c`. Mã suy luận CPU của web tái lập toàn bộ số đếm validation và test từ trọng số tải về. Sai khác tuyệt đối lớn nhất giữa hai ma trận trọng số GPU là 0,00000530. [Notebook Colab](../../notebooks/koc_discovery_gpu.ipynb) · [Mã xuất đặc trưng](../../../apps/backend/scripts/build_discovery_colab.py) · [Kết quả và SHA-256](discovery_colab_gpu_20261230.json).

## Số liệu còn cần nguồn riêng

- **ER.** Tại lần kiểm kê 11:49 UTC ngày 30/12, cả 380 hồ sơ có ER; 344 hồ sơ dùng `history_fallback` và 314 hồ sơ chỉ có một bài trong mẫu hiện tại. ER từ một bài không đại diện chắc chắn cho hiệu suất dài hạn. Web cần giữ số bài, ngày đo và nhãn fallback cạnh chỉ số. Số 0 có thể là kết quả đo thực. Ví dụ ở Thảo Sa, trung vị ER của 12 bài là 0% dù cả mẫu có 8 lượt thích và 1.322 lượt xem.
- **Khán giả.** Tại thời điểm kiểm kê, số hồ sơ có phân bố khán giả, khu vực được khai báo và phí tham khảo đều bằng 0. Tỷ lệ tuổi, giới tính, nơi ở và giờ người xem hoạt động cần báo cáo Analytics do chủ kênh cung cấp với kỳ đo. Có thể dùng số phản hồi trên 1.000 lượt xem để so sánh mức tương tác ngay.
- **Điểm thành phần.** Kiểm tra lại theo ngành chính (nhãn ngành đầu tiên), bậc người theo dõi và nền tảng cho thấy 65/66 nhóm có ít nhất hai tham chiếu AF; nhóm còn thiếu là Phương tiện cơ giới, từ 500.000 người theo dõi. Bảy hồ sơ mới có ER và AF nhưng chưa có PP, CES, PF hoặc Fit. PP và CES cần nội dung cùng bình luận đủ điều kiện; bộ nhập bài công khai hiện không cung cấp bình luận để phân tích. PF cần các mốc tương tác theo thời gian và nhãn kết quả chiến dịch; tỷ lệ ER hiện tại không thay thế dự báo 7 ngày. Fit chỉ có khi đủ cả AF, PP, CES và PF, vì vậy để trống khi thiếu một thành phần. Lần chấm 16 hồ sơ demo nêu ở bản kiểm kê trước là kết quả tại thời điểm đó, không phải tỷ lệ bao phủ toàn bộ 380 hồ sơ hiện tại.
- **Kiểm thử.** 101 kiểm thử liên quan đến AI, brief, danh mục KOC, chỉ số và dự báo đã đạt. Trên Edge, tài khoản Marketing đã đổi brief, giữ bộ lọc chọn tay, chạy gợi ý, mở radar, nhập CPM, xem bảng 19 bài, tìm kênh tương tự và so sánh từ hồ sơ. Ở chiều rộng 390 px, chiều rộng nội dung trang là 390 px và phiên kiểm thử không ghi nhận lỗi JavaScript.

Các số kiểm kê lấy từ `manual_koc_directory` và `ai_koc_corpus`. Số bài lịch sử lấy từ `observed_posts_history` theo hồ sơ. Một số bài chỉ có số đếm nên số caption và số bài quan sát có thể khác nhau. Các cửa sổ 90 ngày và 365 ngày thay đổi theo thời điểm đọc.
