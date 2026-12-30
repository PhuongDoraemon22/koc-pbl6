# Checklist dữ liệu KOC và AI: các mục 1–6

**Mốc kiểm tra:** 26/12/2026
**Ý nghĩa dấu tick:** chỉ đánh dấu khi phần việc đã chạy và có bằng chứng trong dữ liệu/code. “Đã có luồng” không đồng nghĩa “đã đủ dữ liệu cho mọi KOC” hoặc “đã chứng minh độ chính xác nghiên cứu”.

## Checklist tổng

| # | Hạng mục | Hoàn tất toàn bộ? | Hiện trạng đã xác minh |
|---|---|---:|---|
| 1 | Bài đăng công khai và chỉ số từng bài | [ ] | Supabase có 366 hồ sơ. Hồ sơ AnhEm TV trong ảnh hiện có 1 quan sát bài TikTok có nguồn; chưa đủ 10 bài trong cửa sổ 90 ngày để bật dự báo theo ngưỡng hiện tại. |
| 2 | Nhân khẩu học khán giả | [ ] | 0/366 hồ sơ có dữ liệu audience. Trang hồ sơ đã giải thích nguồn cần thiết và không tự đoán giới tính/tuổi từ caption hay follower. |
| 3 | Caption và bình luận tiếng Việt | [ ] | Có 1.638 caption trong 365/366 hồ sơ và 511 bình luận trong 16/366 hồ sơ theo snapshot coverage 26/12. Đây là dữ liệu một phần, chưa đủ cho mọi hồ sơ. |
| 4 | NLP: ngành hàng, cảm xúc và tín hiệu nội dung | [ ] | Model/pipeline có trong ứng dụng, nhưng coverage bình luận và nhãn kiểm chứng chưa đủ để tuyên bố phân tích hoàn chỉnh, chính xác cao cho toàn bộ 366 hồ sơ. |
| 5 | ER và AF có nguồn | [ ] | Hồ sơ trong ảnh có ER trung vị 3,6% và AF thô 0,048 từ 1 bài; AF percentile cần ít nhất 2 hồ sơ cùng cohort có AF. Một bài chưa đại diện ổn định cho KOC. |
| 6 | PF và Fit | [ ] | Chưa có ER forecast model được nghiệm thu/active để tính PF. Fit giữ trống khi thiếu bất kỳ AF, PP, CES, PF; không chia lại trọng số. Viral momentum pilot chỉ xếp hạng đà tăng lượt xem sớm, không thay PF. |

## Việc đã làm và có thể đánh dấu

- [x] Đối chiếu trực tiếp dữ liệu Supabase: 366/366 hồ sơ đang có `audience` rỗng; hồ sơ `anhemtv.vn` có 1 observation với 323.000 view, 11.000 like, 41 comment, 336 share, 262 save.
- [x] Đối chiếu phép ER của observation đó: `(11.000 + 41 + 336 + 262) / 323.000 = 3,6034%`, phù hợp số 3,6% trên giao diện.
- [x] Kiểm tra điều kiện AF: code chỉ tính percentile khi có ít nhất 2 giá trị AF hợp lệ trong cohort. Vì thế một hồ sơ có AF thô vẫn có thể không có điểm AF chuẩn hóa.
- [x] Xác nhận pipeline NLP ngành hàng/cảm xúc và giải thích theo mẫu đã tích hợp; checklist không xem đó là bằng chứng độ chính xác cao khi chưa có tập đánh giá độc lập đủ đại diện.
- [x] Xác nhận ER/AF chỉ tính từ observation có nguồn và đủ đầu vào; thiếu yếu tố thì trả thiếu. PF chỉ dùng model ER đủ điều kiện, còn Fit không tính khi thiếu một trong bốn yếu tố.
- [x] Sửa tab **Khán giả** trong trang chi tiết KOC: khi không có audience, giao diện nói rõ cần dữ liệu từ creator hoặc nguồn được phép, kèm nguồn và thời điểm; không còn trình bày các ô biểu đồ trống như thể đã có dữ liệu.
- [x] Bổ sung cùng thông tin về nguồn và thời điểm vào phần phân tích AI hồ sơ KOC.
- [x] Ghi nhận luồng nhập bài TikTok công khai hiện có đi qua preview/duyệt, lưu URL nguồn và thời điểm quan sát; không dùng Apify trong luồng này.
- [x] So cache TikTok công khai với observation mới nhất trong Supabase và nhập 2 bài mới hơn cho 2 hồ sơ KOC đã có. Cả 2 có đủ view/like/comment/share/save, giữ URL nguồn và thời điểm quan sát; sau nhập xác nhận 2 observation đã lưu, tạo 0 hồ sơ mới.

**Ghi chú về độ mới:** Hai observation trên được nhập sau snapshot coverage trong `koc_data_coverage_20261226.md`. Chúng có caption nhưng chưa tính lại tổng coverage caption; không có bình luận mới nào được nhập trong lượt này.

## Cần gì để tick từng mục còn mở

### 1. Bài đăng và chỉ số

- Cần URL bài TikTok công khai còn truy cập được, có đủ ID creator, ngày đăng, caption và bộ đếm view/like/comment/share/save.
- Chỉ ghi observation khi URL, ID tác giả và ID bài khớp; lưu thời điểm quan sát riêng. Không dùng số rút gọn như “1,2M” làm số chính xác.
- Để đủ ngưỡng giao diện hiện tại, cần tối thiểu 10 bài có đủ chỉ số trong 90 ngày cho từng KOC cần dự báo. Cache hiện có được rà soát nhưng không tạo đủ 10 bài mới cho mọi hồ sơ.

### 2. Nhân khẩu học

- Cần analytics export hoặc số liệu do creator/đơn vị có quyền truy cập cung cấp: tuổi, giới tính, khu vực, sở thích, giờ hoạt động; phải giữ nguồn, ngày đo và phạm vi tài khoản.
- Trang công khai thường không cung cấp các phân bố này. Không thể lấy giá trị chính xác chỉ từ caption, follower hoặc ảnh đại diện.

### 3. Caption và bình luận

- Caption cần gắn với URL bài và ngày đăng. Bình luận cần gắn với URL bài/bình luận, ngày thu thập và loại bỏ thông tin nhận dạng không cần thiết.
- Hiện đã có coverage một phần; cần thêm bài và bình luận công khai hợp lệ cho các hồ sơ còn thiếu. Dữ liệu huấn luyện/đánh giá phải tách riêng; không tự gán nhãn kết quả mô hình thành nhãn vàng.

### 4. NLP

- Cần thêm mẫu tiếng Việt đại diện đủ 19 ngành và các kiểu bình luận; cần tập nhãn do người duyệt xác nhận để đo Macro-F1/precision/recall và so sánh baseline.
- Kết quả NLP hiện có chỉ được áp dụng trên mẫu đã thu thập. Thiếu bình luận thì không thể tạo sentiment/PP/CES đáng tin cho hồ sơ đó.

### 5. ER và AF

- ER theo code dùng trung vị các bài có view cùng các tương tác cần thiết, có URL nguồn và thời điểm hợp lệ. AF dùng tương tác có trọng số và tỷ lệ reach; thiếu follower/view/tương tác thì giữ thiếu.
- Cần nhiều bài mới trong cửa sổ 90 ngày để số trung vị đại diện hơn. AF percentile cần tối thiểu 2 KOC có AF trong đúng cohort so sánh; hiện đây là ngưỡng tính, không phải cam kết độ chính xác.

### 6. PF và Fit

- PF cần model dự báo ER có dữ liệu theo chuỗi, đánh giá theo thời gian trên tập holdout, vượt baseline đã khai báo và được đăng ký active. Model viral momentum hiện tại không phải model PF.
- Fit chỉ xuất hiện khi cả AF, PP, CES và PF đều có. Trọng số là khởi tạo theo mục tiêu, chưa hiệu chỉnh; code không tự phân bổ lại khi thiếu yếu tố.

## Kết luận trạng thái

Các luồng code và một phần dữ liệu đã có, nhưng **chưa thể tick hoàn tất cả 6 hạng mục** vì Supabase không có audience cho bất kỳ hồ sơ nào, dữ liệu bài/bình luận chưa phủ đều, và chưa có ER forecast model đủ điều kiện để tạo PF. Mọi con số thiếu được giữ là thiếu thay vì điền giả. Danh sách này là trạng thái nghiệm thu dữ liệu, không phải lời hứa rằng các phần còn thiếu đã xong.

## Tệp triển khai liên quan

- `apps/web/static/js/marketing/koc-views.js` — hiển thị trạng thái audience trống và yêu cầu nguồn đo.
- `apps/web/static/js/marketing/ai-assistant.js` — nêu nguồn/time requirement cho audience trong phân tích AI.
- `apps/backend/app/modules/metrics.py` — ER, AF, cohort percentile và chính sách Fit.
- `apps/backend/app/modules/studio/ai.py` — điều kiện dự báo ER/PF.
- `apps/backend/app/modules/studio/koc_imports.py` — nhập observation TikTok công khai qua preview.
- `docs/reports/ai/koc_data_coverage_20261226.md` — snapshot coverage dữ liệu ngày 26/12.
