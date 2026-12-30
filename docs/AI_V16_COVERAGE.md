# Đối chiếu AI trên web với HTML v16 — 26/12/2026

Phần Khám phá KOC đã được kiểm tra lại ngày 30/12. Bản cập nhật ghi số liệu trực tiếp của 370 hồ sơ, radar so sánh, chức năng tìm kênh tương tự và kết quả trên tập test 28 KOC. [Số liệu và thực nghiệm Khám phá KOC](reports/ai/kham_pha_koc_20261230.md).

Nguồn mẫu: `KOC.AI Studio — theo vai trò (v16).html`. Đây là prototype; các điểm khán giả, giá và forecast viết sẵn trong mẫu không là dữ liệu thật để đưa sang sản phẩm. Trạng thái dưới đây đối chiếu mã hiện tại và luồng thực thi, không đánh dấu toàn bộ SRS hoàn thành.

Checklist 12 nhóm theo hai lớp “luồng web” và “bằng chứng model”: [AI_FUNCTION_CHECKLIST.md](AI_FUNCTION_CHECKLIST.md).

| Chức năng mẫu | Vị trí nguồn HTML | Web hiện tại và bằng chứng | Trạng thái |
| --- | --- | --- | --- |
| Khám phá theo chiến dịch/bộ lọc | `dkList`, `P.mkoc`, khoảng dòng 744–777 | `marketing/koc-workspace.js`, `ai-assistant.js`; brief/model ngành, lọc, giải thích, mở phân tích; live QA | Đã kiểm luồng chính; điểm là cosine, chưa ranker outcome |
| Bản đồ giá–tương tác | `dkxMap`, dòng 796–797 | `marketing/koc-chart.js`; trước danh mục, đổi phí/followers, cùng nhóm AI, Enter mở hồ sơ; 1440/390 px | Đã kiểm; phí thiếu để trống, có fallback rõ |
| Nhóm đề xuất/nhóm nổi bật | `dkxLine`, `dkxRail`, dòng 792–793 | Gợi ý hiển thị ba thẻ đầu, mở thêm, cùng nhóm trên bản đồ; `profile_quality.py` rà nhà bán hàng/nhà xuất bản | Có nhóm gợi ý; chưa sao chép toàn bộ rail của prototype |
| Hồ sơ có phân tích và nguồn | `dkxPanel`, dòng 798 | `koc-views.js`, AI analyze; bộ đếm/số bài/ngày đo; migrations 028/029 nối số liệu danh mục, nguồn và lịch sử followers | Đã kiểm; demographic còn thiếu nếu chưa có nguồn |
| So sánh KOC/radar | `dkxRadar`, dòng 800 | Chọn tối đa ba KOC và bảng so sánh trong `koc-views.js` | Có so sánh; chưa có radar các trục khán giả/hiệu quả được kiểm chứng, không tạo số thay thế |
| Shortlist chính/dự phòng/rủi ro | `zS`, `zGin`, dòng 667–715 | Form shortlist thường, xác nhận, chống trùng, quyền và audit; AI đội hình đi qua cùng form | Đã kiểm xác nhận/lưu và nhánh đã có |
| Hai–ba phương án chiến dịch | `zSc`, `zCards`, `P.mplan`, dòng 684–705 | `campaign_planning.py`, `/ai/optimize`, `scenarios.js`; nhóm khác nhau, phí thiếu null, nhập/sửa/lưu | Đã kiểm; tối đa ba, có thể ít hơn nếu không đủ nhóm khác nhau |
| Ngân sách/cơ cấu/shortlist có đáp ứng | `P.mplan`, dòng 703 | Scenario Workbench kiểm cơ cấu/giả định/nguồn phí, so sánh kịch bản; `number-inputs.js` dấu số/chọn nhanh | Có nghiệp vụ và luồng AI; không coi tổng followers là unique reach |
| Khoảng kết quả/độ tin cậy | `zFc`, dòng 690 và phần kịch bản | ER lịch sử và P25–P75 quá khứ khi đủ mẫu; CatBoost pilot xếp hạng tăng view 18–30h khi đủ snapshot | Chưa forecast hiệu quả campaign/calibrated; không dùng số mẫu trong HTML |
| Viết caption/kịch bản | Màn nội dung của các vai trò | `content_writer.py`, local Qwen → sửa → kiểm → form lưu có xác nhận; `ai-marketing-product-live-qa.json` | Đã kiểm hai dạng thật; LLM pretrained, chưa fine-tune riêng |
| Kiểm nội dung/brand/brief | Màn nội dung/duyệt | Luật + ViSoBERT/E5 có nguồn; người dùng sửa và người duyệt quyết định | Có luồng; chưa gold compliance/intent miền KOC độc lập |
| Tóm tắt hỗ trợ quyết định | Màn thương lượng/phê duyệt/kết quả | Template dữ liệu được cấp quyền; `ai-role-flow-live-ui.json`, bốn vai trò | Đã kiểm; không tự chốt giá/duyệt hoặc đổi quyền |
| Admin dữ liệu/model/Colab | Màn Admin | Preview/commit → snapshot/nhãn/duyệt → signed ZIP/T4 → checkpoint/hash/CPU/source → kích hoạt riêng | Có thực thi; v4 ngành active, v5/v6 chưa phát hành; CatBoost viral pilot active |
| Theo dõi và train lại | Màn Admin/theo dõi | Migration 026/027, job 5 phút, ngưỡng/tuần/queue; SQL RAM + HTTP/UI thật | Mã/luồng đã kiểm; chưa đủ 3/4 tuần forecast/Actual thật |

Minh chứng gần nhất: 790 kiểm thử backend/AI; `data/reports/ai-v16-product-live-qa.json`, `data/reports/ai-role-flow-live-ui.json`, `data/reports/ai-marketing-product-live-qa.json` và `docs/reports/ai/number_inputs_ui_qa_20261226.json`. Ảnh riêng là artifact QA, không chứa credential và không thay benchmark model. Xem [hướng dẫn thao tác](AI_WEB_PRODUCT_GUIDE.md), [checklist 12 nhóm](AI_FUNCTION_CHECKLIST.md) và [báo cáo thí nghiệm](AI_EXPERIMENT_REPORT.md).

## Cập nhật luồng trợ lý AI Marketing — 25/12/2026

- Điều hướng Marketing có trang `#/ai/tools` liệt kê đủ 12 nhóm và mở các luồng hiện có. AI được gom thành một mục trên sidebar; hàng đợi cải thiện và theo dõi model nằm trong trang AI, còn dialog “Tất cả công cụ” cũng có lối tắt AI. Trang giữ trợ lý khám phá KOC để người dùng chạy gợi ý ngay.
- Gợi ý theo thương hiệu gọi `POST /api/v1/ai/brands/recommend`. Nó dùng brief và semantic retrieval hiện có. Lịch sử shortlist nhóm chính/dự phòng/cần theo dõi của chiến dịch cùng thương hiệu trong tenant chỉ để giải thích; truy vấn dùng JWT người gọi và loại campaign/company có `metadata.is_demo=true`.
- Cập nhật 26/12: shortlist cũ không còn làm tăng điểm. Chỉ kết quả từng KOC có nguồn, kỳ đo hợp lệ và có ít nhất hai KOC đo được trong cùng chiến dịch mới tạo phân vị tương tác để điều chỉnh semantic rank; trọng số tối đa 20%. Không có kết quả đo thì giữ thứ tự theo brief. `brand_rank_score` là điểm thứ tự heuristic, không phải Fit hoặc xác suất thành công.
- Gọi thử endpoint brand recommendation trên chiến dịch demo trả HTTP 200 và 3 gợi ý ở trạng thái cold-start; lịch sử campaign demo bị loại và không có outcome được dùng. Đây là smoke test luồng, không phải bằng chứng ranker đã học từ thương hiệu.
- Kịch bản cộng số trung vị theo bậc KOC như trước; khi đủ ít nhất 5 bài hợp lệ trong một hồ sơ, UI còn hiển thị P25–P75 của quan sát lịch sử. Khoảng này không phải khoảng dự báo. Fit tiếp tục để thiếu khi thiếu PF thay vì bịa.
- Phân tích hồ sơ hiện trả trụ cột ngành theo nhãn model và phân bố theo tháng đăng từ bài đã lưu; tỉ trọng chỉ mô tả mẫu quan sát. Migration 029 đã áp dụng vào Supabase ngày 25/12/2026 (`Success. No rows returned`): hồ sơ trả tối đa 24 lần đo followers có nguồn, UI hiển thị lịch sử theo ngày và ghi rõ dữ liệu không dùng làm nhãn huấn luyện. Mã rà follower tăng từ hai snapshot trong 30 ngày (ngưỡng 50%) chỉ gắn cờ xem lại; không kết luận gian lận.
- Ngày 26/12/2026 đã train CatBoost pilot trên Colab T4 để xếp hạng đà tăng view sớm, import/kích hoạt riêng trong Supabase và kiểm local inference. 5/5 KOC shortlist QA thiếu đủ bộ snapshot; UI giải thích thiếu dữ liệu. V4 ngành vẫn active; v5/v6 chưa phát hành. Chi tiết ở [báo cáo viral momentum](reports/ai/viral_momentum_pilot_20261226.md).
- Bản đồ trong v16 là biểu đồ bong bóng phí–ER (có trục follower–ER khi thiếu phí), không phải bản đồ địa lý. Web đã có biểu đồ này trong trang khám phá và có nút đưa nhóm KOC vừa gợi ý lên biểu đồ.
- Quyết định dataset và giới hạn license/domain được ghi ở [AI_DATASET_DECISIONS.md](AI_DATASET_DECISIONS.md). ViTIED đã dùng riêng cho pilot học thuật; KOL.gov.vn CSV được tải kiểm schema nhưng không nhập vì thiếu ngày đo từng dòng và nhiều ô trống/0.

## Dọn bố cục role — 25–26/12/2026

- Menu Quản lý Marketing và Quản trị doanh nghiệp đã gom thành nhóm công việc chính, kiểm soát/phê duyệt, hiệu quả/báo cáo và AI/chất lượng; menu Admin hệ thống có nhóm quản trị hệ thống và AI/chất lượng. Mục đang mở tự bung nhóm chứa nó.
- Trang Model & Colab của Admin hiển thị model đang phục vụ trước; model thử nghiệm/lịch sử và khu vực nạp checkpoint được thu gọn để giảm chiều dài trang. Các action quản trị và chi tiết model vẫn còn trong nhóm mở rộng.
- Kiểm tra giao diện ở 390 px cho các role và màn campaign approval / AI data; QA lại cả bốn vai trò ở 1440/390 px ngày 26/12, không có lỗi JavaScript. Regression backend/AI ngày 26/12: 790 passed, 0 failed, một cảnh báo deprecation.
