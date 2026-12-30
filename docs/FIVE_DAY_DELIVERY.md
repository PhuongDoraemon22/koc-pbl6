# Kế hoạch hoàn thành và nghiệm thu trong năm ngày

Ngày chốt kế hoạch: 15/12/2026. Phạm vi theo lựa chọn người dùng: SRS KOC.AI trong dự án và các chức năng AI đã giao thêm. Mobile do thành viên khác thực hiện; đợt này tập trung web/backend/AI, dữ liệu và tài liệu bảo vệ. Không đổi bộ giao diện hoặc quy trình duyệt đã chốt chỉ để kịp thời hạn.

## Nguồn và mốc đã có

- SRS: `KOC.AI — Đặc tả yêu cầu phần mềm (SRS).docx`, bản 1.0 ngày 14/10/2026. Có 108 yêu cầu chức năng, 11 quy tắc nghiệp vụ, 11 yêu cầu phi chức năng và 14 ca nghiệm thu được trích vào [SRS_ACCEPTANCE.csv](SRS_ACCEPTANCE.csv). Hai dòng APP trong bảng đối chiếu phiên bản không được tính là chức năng mới.
- `Bao_cao_updated_v2.docx` hiện là tài liệu VietHeritage/PBL5, không phải báo cáo KOC.AI. Giữ nguyên để nhóm sử dụng như mẫu nếu cần; không dùng nội dung, công nghệ hoặc kết quả trong đó để mô tả KOC.AI.
- Đã chạy lại toàn bộ test ở đầu đợt: **793 passed**. Sau đó bổ sung kiểm tra provenance AIX-03, bộ test AI 12/12 qua. Đây là kết quả phần mềm, không phải độ chính xác AI.
- Hai model phân loại đã train thật trên Colab và active trên Supabase; có notebook thực thi, trọng số, metrics và hash. Xem [báo cáo thực nghiệm AI](AI_EXPERIMENT_REPORT.md) và [Word](reports/ai/BAO_CAO_AI_KOC_AI.docx).
- Marketing đã có bài kiểm thử từ bản nháp đến đóng qua ba KOC, ba nội dung và sáu khoản chi trong database tạm. Giao diện/báo cáo cũng đã đọc thử trên Supabase thật. Chưa dùng hợp đồng/chi trả/số đo giả để dựng một chiến dịch kinh doanh thật.

## Thứ tự năm ngày

| Ngày | Công việc chính | Điều kiện hoàn thành |
| --- | --- | --- |
| 1 | Khóa số liệu, viết chương AI, đối chiếu cam kết | Word/Markdown, bảng split/lớp, cấu hình train, metrics, confusion matrix, phiên bản/hash và danh sách mục SRS còn thiếu đều có nguồn. Đã có bản đầu của các tài liệu này. |
| 2 | Nghiệm thu web bốn vai trò theo từng mục bắt buộc | Sửa lỗi chặn luồng, đối chiếu ngân sách/so chuẩn/bộ nhớ/quyền duyệt; mỗi mục có bằng chứng riêng. Không đánh dấu toàn bộ nhóm đã xong chỉ vì đã có menu. |
| 3 | Đánh giá AI và kiểm tra tích hợp với mobile | Giữ model đã chạy ổn, phân tích lỗi từng lớp, kiểm thử bộ truy vấn brief có nguồn, bàn giao API/session/CSRF và hạn chế cho thành viên mobile. Chỉ train model mới khi dataset và cách đánh giá hợp lệ. |
| 4 | Chốt bản triển khai và diễn tập | Chạy checklist tạo/lưu/tải lại/duyệt/xuất báo cáo; kiểm tra tệp hợp đồng và quyền tenant; diễn tập với dữ liệu được phân biệt thật/demo; lưu ảnh, video và phương án chạy dự phòng. |
| 5 | Đồng bộ báo cáo và bản demo cuối | Đóng băng tính năng, chỉ sửa lỗi chặn; khớp mọi bảng/ảnh/số liệu với phiên bản nộp; tập trả lời câu hỏi và lưu gói mã/model/tài liệu có checksum. |

## Các mục không được báo đã hoàn thành

| Mục | Trạng thái cần ghi đúng |
| --- | --- |
| CAM-03, AIX-02, APR-01/04 | Có kịch bản, gợi ý nội dung và hồ sơ; chưa đầy đủ dự báo hiệu quả/so chuẩn/Fit theo toàn bộ yêu cầu. |
| DEC-03/04, AIX-04/06, AT-12 | Chưa có model dự báo ER được train/active và đối chiếu Predicted–Actual được nghiệm thu. Không tạo sai số hoặc độ tin cậy giả để lấp ô trống. |
| ORG-03/04, DEC-01/02/07 | Phải kiểm tra riêng bảng chuẩn theo ngành, công thức, bật/tắt và nguồn dữ liệu. Tìm kiếm chiến dịch bằng embedding chưa chứng minh đã đáp ứng hết các mục này. |
| COL-04, APR-10, BR-08 | Có chênh lệch giữa ‘đợt cuối luôn duyệt’ trong SRS và chính sách ngưỡng đang giữ theo quy trình đã chốt trước. Cần ghi rõ khi nghiệm thu; không tự đổi quyền trong lúc soạn báo cáo. |
| NFR-04, NFR-11 | Chưa có bằng chứng đầy đủ về tải 100 chiến dịch/500 KOC và mọi trình duyệt được nêu; không đổi tên kiểm thử Edge thành nghiệm thu Safari/Firefox. |

Ngưỡng 90 cặp feature/outcome và kỳ bảy ngày là hợp đồng của pipeline ER hiện tại, không phải một định luật rằng mọi bài toán AI phải chờ bảy ngày. Kho hiện chỉ có một cặp ngày ứng viên cách nhau 6–8 ngày của cùng KOC; chưa đủ để tuyên bố train dự báo xong. Nếu dùng dataset lịch sử khác, phải chứng minh cùng định nghĩa mục tiêu, thời điểm feature/outcome và cách chia tập; không dùng số liệu thu sau để giả thành feature đã biết trước.

SRS đưa email/Zalo/push, lịch tự gửi báo cáo và một số mở rộng vào Phụ lục C. Những mục đó không tự trở thành việc bắt buộc trong năm ngày chỉ vì có tên trong prototype. Việc người dùng yêu cầu AI thật vẫn được giữ là phần giao thêm; không viện Phụ lục C để coi hai model thử nghiệm là hoàn tất mọi bài toán AI.

## Tái lập tài liệu

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps/backend/requirements-report.txt
.\.venv\Scripts\python.exe -m apps.backend.scripts.build_ai_report
.\.venv\Scripts\python.exe -m apps.backend.scripts.build_srs_checklist
```

Generator AI chỉ đọc các bằng chứng local đã tải từ Colab; kiểm tra số liệu với confusion matrix và checksum, không train lại hoặc đọc credential. Generator SRS trích yêu cầu từ DOCX, giữ lại các cột trạng thái/bằng chứng/người phụ trách đã sửa thủ công khi chạy lại. Checklist là công cụ nghiệm thu, không phải cam kết mọi dòng đã qua.
