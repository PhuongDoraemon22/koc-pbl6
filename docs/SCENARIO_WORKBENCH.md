# Kịch Bản Chiến Dịch

Đối chiếu phần `mplan`, `zSc`, `zCur`, `zPk`, `zFc` và các override cuối trong HTML v16 gốc. Giữ phong cách Studio, màu pastel, viền và bóng gốc. Màn chỉnh trực tiếp thay thế form kịch bản tối giản trước đây.

## Bật Chức Năng

Đã chạy tới `010`: chạy **`database/supabase/011_scenario_workbench.sql`** trong Supabase SQL Editor rồi tải lại `/app#/campaign/scenarios`. Chưa tự áp dụng migration lên Supabase thật. Không cần seed lại, không tạo KOC hoặc dữ liệu AI.

`011` chạy lại được, không xóa phương án cũ. Không chạy lại `006` hoặc `008` sau `011`: sẽ thay bộ điều phối lệnh đã được bọc. Nếu cần replay migration trên môi trường phát triển, chạy đúng thứ tự tới `011`.

## Đối Chiếu

| HTML gốc | Web hiện tại |
| --- | --- |
| Ba phương án A/B/C, đang thử khác với đã chọn | Thẻ chuyển phương án, nhân bản, tạo/xóa; tối đa ba bản lưu mới. Đổi thẻ không thay lựa chọn gửi duyệt. Dữ liệu cũ có hơn ba bản vẫn được giữ và sửa/xóa được |
| Chỉnh ngay trên màn hình | Tên, mô tả, ngân sách bằng thanh kéo hoặc nhập số, tỷ lệ KOC/quảng cáo, bộ tăng giảm số KOC lớn/vừa/micro, định dạng và nền tảng |
| Shortlist có đáp ứng | Đối chiếu Main + Backup thật theo ngưỡng lớn >=300.000, vừa >=100.000 và <300.000, micro <100.000 người theo dõi. Hồ sơ thiếu số người theo dõi tách riêng, không tự xếp micro. Có tên và đường mở shortlist |
| Chi phí và lý do | Nhập phí tham chiếu từng nhóm, chi phí sản xuất và nguồn giả định. Tính phí KOC = số lượng × phí tham chiếu; quảng cáo = ngân sách × tỷ lệ; tổng = KOC + sản xuất + quảng cáo. Tỷ lệ KOC là hạn mức phân bổ, không cộng trùng vào tổng chi |
| So sánh phương án | Ma trận tiêu chí theo cột phương án: ngân sách, cơ cấu, nền tảng, định dạng, chi phí, dư/thiếu. Chỉ tô chi phí thấp nhất khi mọi phương án có đủ giả định; không gọi đó là phương án hiệu quả nhất |
| Thử thay đổi | Thêm KOC từng nhóm, bớt KOC lớn, tăng quảng cáo 10 điểm % nếu không vượt phân bổ; tính chênh chi phí đã biết. Đổi định dạng phải nhập lại giả định sản xuất, không dùng hệ số tự tạo |
| Chọn phương án gửi duyệt | Chỉ bản đã lưu, Marketing phụ trách và còn giai đoạn chuẩn bị mới được chọn. BE kiểm tra ngân sách chiến dịch, tổng chi và hạn mức KOC nếu tính được. Sửa bản đã chọn vượt ngân sách vẫn không thể lách qua bước gửi hồ sơ |
| Định hướng chiến lược | Xem/sửa mục tiêu, sản phẩm, khán giả, phong cách và số KOC dự kiến qua lệnh chiến lược đã có |

## Dữ Liệu Và AI

- Phí tham chiếu là **giả định do người dùng nhập**, không phải báo giá đã xác minh của KOC. Bắt buộc ghi nguồn khi nhập bất kỳ khoản giả định nào, kể cả số 0. Không tự lấy phí mặc định 12/6/2,5 triệu hay hệ số sản xuất 8% trong prototype.
- Ô trống là chưa biết; số 0 là khoản đã nhập rõ ràng. Chưa đủ giả định thì không hiển thị tổng/tiết kiệm giả. Cảnh báo phân bổ và shortlist là quy tắc số học, không phải đánh giá rủi ro AI.
- Có thể lưu/chọn phương án chưa đủ giả định để tiếp tục lập kế hoạch. Chọn phương án không tự thêm KOC, tạo hợp đồng, đổi ngân sách chiến dịch hay chứng minh đủ điều kiện triển khai. Gửi hồ sơ và triển khai vẫn qua checklist thật.
- Các ô lượt xem, tương tác, đơn hàng, doanh thu, ROAS và độ tin cậy ghi **Chưa có dự báo**. Tối ưu mix tự động, dự báo hiệu quả/what-if hiệu quả và khuyến nghị AI để cuối. Không đưa công thức giả của prototype vào dữ liệu thật.
- Snapshot hồ sơ giữ bản phương án đã gửi; bản nháp sau này không ghi đè lịch sử hồ sơ. Khi sửa phương án thủ công, xóa các cột dự báo cũ của phương án đó.

## An Toàn Và Kiểm Thử

RPC tự xác thực JWT, tenant/chủ/role/trạng thái; khóa chiến dịch, kiểm tra `updated_at`, whitelist và request idempotency. Helper chi phí và hàm nghiệp vụ cũ không cấp quyền gọi trực tiếp cho client. Lệnh kịch bản có xác thực riêng để backend báo đúng thiếu migration `011`, không nhầm lỗi mạng thành thiếu database.

FE cảnh báo bản nháp khi đổi thẻ, đổi chiến dịch, đổi mục, chỉnh chiến lược hoặc tải lại; giữ dữ liệu khi lỗi. Retry cùng nội dung dùng lại request ID. Lỗi xung đột có nút tải bản mới và xác nhận bỏ bản nháp.

`test_scenario_workbench.py`, `scenario_model.mjs`, `operations_postgres.mjs` và `campaign_workflow_qa` kiểm tra schema, số học/null/0, phân nhóm shortlist, lưu/tải lại/nhân bản/xóa/chọn, giới hạn ba bản, quyền/version/retry, ngân sách, migration replay và màn hình desktop/mobile. Dữ liệu tổng hợp kiểm thử chỉ nằm trong PostgreSQL trong RAM, không ghi Supabase hay dùng để train AI.
