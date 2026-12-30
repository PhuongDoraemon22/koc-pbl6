# Checklist 12 chức năng AI trên web

Rà theo luồng người dùng. Checkbox đánh dấu chức năng đã có thể dùng end-to-end và đầu ra nêu rõ nguồn/phạm vi; **không đồng nghĩa model đã đạt độ chính xác nghiên cứu hay dữ liệu phủ đủ mọi KOC**. **11/12 luồng chức năng đã hoàn thành.** Mức độ tin cậy và giới hạn dữ liệu của từng luồng được ghi ngay bên dưới.

- [x] **1. Khám phá KOC** — Bản đồ, bộ lọc, hồ sơ, số liệu nguồn và shortlist chạy trên Supabase thật. Thẻ hiển thị số bài trong 90 ngày, số bài dùng tính ER, và cảnh báo khi phải dùng lịch sử. Ngày 30/12/2026 có 373/373 hồ sơ với ER tham chiếu từ quan sát có nguồn; 35/373 hồ sơ có ít nhất 10 bài hợp lệ trong 90 ngày; phí đã xác nhận 0/373. Bản đồ tải 100 hồ sơ mỗi lượt. Thiếu mẫu được giữ rõ ràng.
- [x] **2. Gợi ý KOC cho chiến dịch** — Brief tiếng Việt tạo gợi ý, đồng bộ trên bản đồ và hiển thị bài gốc làm bằng chứng. Chỉ hồ sơ có caption và URL bài đăng thật mới được xếp hạng; hồ sơ chỉ có bio bị loại. UI nêu số bài đối chiếu, ngày bài gần nhất và phí chưa xác nhận. E5/cosine hiện chỉ là thứ tự tương đồng nội dung, chưa được hiệu chuẩn thành Fit/xác suất; chưa có benchmark relevance độc lập nên chưa khẳng định độ chính xác cao.
- [x] **3. Gợi ý KOC theo thương hiệu** — Dùng lịch sử chiến dịch cùng thương hiệu/doanh nghiệp; shortlist cũ chỉ giải thích lịch sử, outcome có nguồn và ngày đo hợp lệ mới điều chỉnh thứ hạng. UI cho biết số chiến dịch, lượt KOC và kết quả đo thực sự có. Khi chưa có outcome, hệ thống ghi rõ cold start và chỉ xếp theo nội dung khớp brief. Nguồn kết quả do người dùng khai báo, chưa được xác minh độc lập; dữ liệu hiện tại chưa đủ để đánh giá chất lượng xếp hạng thương hiệu.
- [x] **4. Phân tích hồ sơ KOC** — Hiển thị trụ cột nội dung, cảm xúc/bình luận, tín hiệu mua sắm, cảnh báo và chỉ số đủ đầu vào. Kết quả kèm số bài/bình luận và số mẫu ER/AF đã dùng; mỗi điểm còn thiếu có lý do. Có 505 bình luận trong 16 hồ sơ tại lần kiểm kê trước các bài mới; chưa có tập gold độc lập/IAA để xác nhận sentiment, PP và CES trong miền KOC Việt Nam. Không coi các điểm này là độ chính xác đã kiểm chứng.
- [x] **5. Kiểm tra độ tin cậy và an toàn thương hiệu** — Web trả cảnh báo, lý do và bằng chứng liên quan để người dùng xem xét; người dùng vẫn quyết định. Luồng đã được kiểm tra.
- [x] **6. Dự báo hiệu quả và viral** — Luồng trả ER/lượt xem lịch sử, chỉ bật dự báo ER khi model đã qua baseline và đủ đầu vào, và xếp hạng đà tăng view sớm bằng pilot CatBoost GPU khi bài có nguồn/số đo. API và UI nêu coverage riêng cho lịch sử, dự báo ER và viral. Trên chiến dịch QA Supabase: 5/5 có mốc lịch sử, 0/5 có dự báo ER từ model, 0/5 đủ input viral. Pilot không dự báo final views, đơn hàng, doanh thu, ROAS hoặc xác suất viral; độ chính xác chưa được nghiệm thu độc lập.
- [x] **7. Gợi ý kịch bản chiến dịch** — AI tối ưu đội hình có thể đưa phương án vào bản nháp; người dùng chỉnh, lưu và so sánh nhiều kịch bản. Khi đổi số lượng theo bậc KOC, màn hình cập nhật mốc lượt xem/tương tác từ trung vị lịch sử và hiện coverage cùng P25–P75 nếu đủ bài. Đây là tham chiếu quá khứ, không phải dự báo nhân quả từng phương án. Phí chưa xác nhận, doanh thu và outcome tương tự vẫn để thiếu; QA đã kiểm tra lưu bản nháp không bịa phí.
- [x] **8. Hỗ trợ tối ưu ngân sách** — So sánh đội hình theo ngân sách và phí đã có nguồn; giá chưa xác nhận được giữ ở trạng thái cần hỏi, không tự điền.
- [x] **9. Gợi ý viết caption và kịch bản** — Model local tạo caption hoặc Shotlist tiếng Việt từ brief. Có thể chọn KOC trong chiến dịch để tham khảo tối đa ba caption công khai có URL; không chép câu chữ. Shotlist chia ba cảnh, kiểm tra đủ trường và tổng thời lượng, cho sửa toàn văn, viết lại từng cảnh, tải `.txt` và lưu thành bản nháp. Đầu ra vẫn cần người dùng duyệt; không tự xuất bản.
- [x] **10. Kiểm tra nội dung theo quy tắc thương hiệu** — Kiểm nội dung bắt buộc, từ cần tránh và công bố hợp tác. API đã trả HTTP 200 sau sửa lỗi nạp XLM-R; kết quả hỗ trợ rà soát, không thay quyết định của người duyệt.
- [ ] **11. Học từ kết quả chiến dịch** — Có form nhập Actual, theo dõi sai lệch và ngưỡng đề nghị train lại. Chưa có đủ outcome campaign đúng kỳ để chứng minh model đã học/cải thiện; không tự tạo dữ liệu nghiệm thu.
- [x] **12. Hỗ trợ lập báo cáo** — Tóm tắt dữ liệu đã xác nhận, nguồn và phần còn thiếu; không tự bịa số liệu.

## Đã làm và kiểm tra trong lượt 26/12

- Hoàn tất lại luồng 1–4: KOC không có bài đăng gốc không được đưa vào danh sách AI gợi ý; dữ liệu phủ và độ cũ được trình bày cùng kết quả; gợi ý thương hiệu báo rõ số outcome; phân tích hồ sơ giải thích từng điểm còn thiếu.
- Regression cuối: 792 passed, 0 failed; JavaScript syntax check cho module kịch bản marketing đã qua.
- Smoke trên Supabase thật: danh bạ 366 hồ sơ; brief tạo 10 gợi ý từ 260 bài có nguồn, 98/99 hồ sơ đủ bài trong phạm vi TikTok và 1 hồ sơ không có bài gốc bị loại; cả 10 kết quả đều có URL bằng chứng. Phí xác nhận hiện có 0.
- Phân tích hồ sơ và gợi ý thương hiệu đều trả HTTP 200; màn hình phân tích hiện số mẫu và lý do thiếu điểm. Chiến dịch demo thương hiệu đang cold start, 0 chiến dịch lịch sử và 0 outcome đủ điều kiện.
- Browser smoke cho bản đồ, brief recommendation và mở phân tích hồ sơ chạy qua; không ghi nhận JavaScript error, không lưu screenshot.

- Sửa lỗi import XLM-R trên Windows khi `torchvision` tùy chọn không tương thích; test suy luận CPU thành công cho model ngành 19 lớp và sentiment 3 lớp.
- Marketing QA chạy trên Supabase thật: bản đồ có 12 hồ sơ, 10 gợi ý đồng bộ bản đồ, shortlist có xác nhận, hai phương án chiến dịch, model viral active và thông báo rõ khi shortlist không có input.
- Coverage API/UI cho dự báo: chiến dịch QA có 5 KOC; cả 5 có ER/lượt xem lịch sử, 0 có forecast ER từ model và 0 đủ đầu vào viral. Đã thêm coverage theo shortlist và theo nhóm số lượng kịch bản; không thay thiếu dữ liệu bằng số 0.
- Writer QA tạo, sửa và lưu caption/kịch bản; content check trả HTTP 200; không xuất bản.
- QA bốn vai trò chạy ở 1440/390 px, không có lỗi JavaScript.
- Regression: 792 passed, 0 failed; còn 1 cảnh báo deprecation Starlette/httpx.
- CSV KOL.gov.vn được tải để kiểm schema nhưng không nhập vào hệ thống: có nhiều trường 0/trống và không có ngày đo trên từng dòng.

## Những giới hạn còn lại

Checkbox hoàn thành luồng không chứng nhận độ chính xác thống kê. Mục 6 có ER lịch sử và viral pilot nhưng chưa có dự báo ER đủ điều kiện trên chiến dịch QA; mục 7 là lập phương án theo thống kê cohort, không phải cam kết kết quả. Mục 11 vẫn cần outcome chiến dịch đo đúng kỳ để chứng minh model đã học/cải thiện. Với mục 1–4, dữ liệu mới vẫn cần được thu thập/duyệt để tăng coverage; không tự điền từ 0 thành số dương. Báo cáo dữ liệu và thí nghiệm:

- [Độ phủ KOC từ Supabase](reports/ai/koc_data_coverage_20261226.md)
- [Pilot xếp hạng đà tăng lượt xem](reports/ai/viral_momentum_pilot_20261226.md)
- [Trạng thái bàn giao và QA](AI_DELIVERY_STATUS.md)

## Cập nhật ngày 30/12/2026

- Đã nhập 16 bài TikTok công khai của Châu Lười Makeup (@chouchinchan), Nghĩa | một lít son (@nghiamotlitson) và Nguyễn Ngọc Xuân Nhi (@xuannhilamgido). ID tác giả, ID bài, URL canonical, ngày đăng và lượt xem/tương tác được khớp trước khi commit; các quan sát mới còn bị loại khỏi train ngành chờ duyệt nhãn. Hồ sơ hiện có 373, tổng quan sát bài là 2.310.
- Sửa nhóm so sánh AF để bỏ qua alias ngành bị lỗi khi hồ sơ đã có nhãn đọc được. Mô hình khám phá KOC dùng bộ hạng mục 19 ngành đang có trong snapshot được duyệt. Con số 14 người dùng nhớ chưa có danh sách chuẩn hoá trong repo để đối chiếu, vì vậy danh mục và model chưa được gom ngầm.
- Bản đồ dùng RPC trang 100; corpus AI lấy song song tối đa hai lô theo quyền người gọi. Bộ tìm kiếm E5 nạp trước vector của 1.062 caption để giảm suy luận lặp lại trong phiên hiện tại. Chỉ ghi nhận thời gian sau khi chạy smoke trình duyệt.
- 113 bài trong Supabase được đo quanh ngày thứ bảy thuộc 28 creator. Chỉ 9 bài có ít nhất 10 bài lịch sử đã quan sát trước mốc dự đoán. Đây chưa đủ các fold train/validation/test tối thiểu cho model PF bảy ngày. Không điền PF/Fit bằng giá tham khảo, ER hiện tại hay điểm viral 18–30 giờ.
- Chấm trực tiếp 16 hồ sơ demo sau khi bổ sung: AF có 15/16, PP 16/16, CES 15/16; PF và Fit chính thức 0/16. Chưa hồ sơ nào trong mẫu này có đủ cả năm chỉ số; không dùng dữ liệu thiếu để tạo Fit chính thức.
- Có thêm Fit tham khảo riêng: chuẩn hóa trọng số trên các yếu tố hiện có khi đủ ít nhất 3/4 yếu tố và độ phủ trọng số gốc từ 60%. Fit theo SRS vẫn giữ điều kiện đủ AF/PP/CES/PF; điểm tham khảo hiển thị độ phủ và không xếp chung với Fit đủ dữ liệu. Chi tiết: [Fit tham khảo khi thiếu yếu tố](reports/ai/fit_reference_missing_data_20261230.md).
- Shotlist local v3 nhận brief chiến dịch, nền tảng, người xem, giọng văn, yêu cầu và caption công khai của KOC được chọn; mỗi cảnh yêu cầu mục tiêu, hình ảnh, hành động, góc quay, thoại, chữ trên màn hình, thời lượng, sản phẩm, CTA và ghi chú quay. Khi viết lại riêng một cảnh, backend giữ thời lượng cảnh và từ chối nếu Shotlist hiện tại chưa đủ ba cảnh hợp lệ.
- Bộ kiểm thử mới nhất sau thay đổi Shotlist và Fit tham khảo: **802 passed, 0 failed**; còn 1 cảnh báo deprecation Starlette/httpx. Node syntax check đã qua cho `content-writer.js`, `ai-assistant.js`, `koc-views.js` và `workbench.js`. Chưa chạy suy luận model thật hoặc kiểm thử tương tác trình duyệt trong lượt thay đổi này.
