# Trạng thái bàn giao AI web — cập nhật 30/12/2026

Web đang chạy tại `http://127.0.0.1:8000/app`. Supabase kết nối được; model ngành hàng, cảm xúc và pilot xếp hạng đà tăng lượt xem đều đang được đăng ký. Model chạy cục bộ, không gọi dịch vụ AI bên ngoài. Mobile do thành viên khác phụ trách.

## Đã chạy và kiểm tra lại

- Regression backend/AI gần nhất: **802 passed**, 0 failed; còn một cảnh báo deprecation từ Starlette/httpx.
- QA Supabase thật trên Marketing, Quản lý Marketing, Quản trị doanh nghiệp và Admin: hoàn tất ở 1440 px và 390 px, không có lỗi JavaScript.
- Marketing: bản đồ KOC, mở hồ sơ bằng bàn phím, bộ lọc tiếng Việt từ brief, 10 gợi ý đồng bộ với bản đồ, nhóm shortlist, hai phương án chiến dịch và lưu nháp đã kiểm tra.
- Writer local Qwen3: tạo, sửa và lưu nháp caption cùng Shotlist video tiếng Việt; kiểm tra nội dung trả HTTP 200 sau khi sửa lỗi nạp model XLM-R trên Windows. Không đăng nội dung.
- Ô nhập số: phân tách hàng nghìn theo kiểu Việt Nam, preset chọn nhanh, kiểm tra min/max, đơn vị, reset và loại trừ ID đã kiểm tra.
- Viral momentum: migration Supabase 032 đã chạy, CatBoost pilot được import và kích hoạt; runtime local sẵn sàng. UI báo rõ khi thiếu nguồn và không tạo điểm cho hồ sơ thiếu dữ liệu.
- Dự báo/kịch bản: API trả coverage riêng cho ER lịch sử, forecast ER và viral; trang phương án cập nhật mốc lịch sử theo bậc KOC và số lượng khi chỉnh draft, đồng thời ghi ngày dữ liệu. Smoke Supabase chiến dịch QA: 5/5 có ER/lượt xem lịch sử, 0/5 đủ điều kiện forecast ER, 0/5 đủ input viral. Chi tiết: [QA dự báo và kịch bản](reports/ai/forecast_scenarios_live_qa_20261226.md).

Minh chứng mới nhất:

- [QA chức năng Marketing và chiến dịch](../data/reports/ai-v16-product-live-qa.json)
- [QA giao diện bốn vai trò](../data/reports/ai-role-flow-live-ui.json)
- [QA writer, lưu nháp và kiểm nội dung](../data/reports/ai-marketing-product-live-qa.json)
- [QA ô nhập số](reports/ai/number_inputs_ui_qa_20261226.json)
- [Báo cáo huấn luyện viral momentum](reports/ai/viral_momentum_pilot_20261226.md)
- [Phụ lục Word để đưa vào báo cáo đồ án](reports/ai/PHU_LUC_VIRAL_MOMENTUM_20261226.docx)
- [Độ phủ dữ liệu KOC từ Supabase](reports/ai/koc_data_coverage_20261226.md)

## Checklist nghiệm thu AI

Checklist chi tiết 12 nhóm chức năng ở [AI_FUNCTION_CHECKLIST.md](AI_FUNCTION_CHECKLIST.md). Hiện **11/12 luồng chức năng đã hoàn thành end-to-end**; checkbox xác nhận thao tác người dùng và cách trình bày đầu ra, không xác nhận độ chính xác nghiên cứu. Mục 6–7 hiện được dùng như tham chiếu lịch sử/kịch bản và pilot có giới hạn; không được trình bày thành dự báo doanh thu hay độ chính xác đã nghiệm thu. Mục 11 chờ outcome campaign thật để kiểm chứng vòng học.

Các giới hạn còn thật:

- Snapshot ngày 30/12 có 373 hồ sơ và 2.310 quan sát bài. 373 hồ sơ có ER tham chiếu từ quan sát có nguồn/lịch sử; 35/373 có ít nhất 10 bài hợp lệ trong 90 ngày; phí đã xác nhận 0/373. Xem bảng theo ngành trong [báo cáo Khám phá KOC](reports/ai/kham_pha_koc_20261230.md).
- Cửa sổ chỉ số trong ảnh người dùng lọc ra ba hồ sơ, mỗi hồ sơ chỉ có 0–2 bài hợp lệ trong 90 ngày; không thể suy ra AF/ER đủ tin cậy cho cửa sổ đó.
- 5 KOC trong shortlist chiến dịch QA đều có một mốc ER/lượt xem lịch sử nhưng không có bài gần đây đủ cả nguồn và bộ đếm để model viral chấm; không KOC nào đủ điều kiện dự báo ER từ model trong lần smoke này. Trong 12 hồ sơ đầu danh bạ, 1 hồ sơ có 20 bài đủ input; điều này chưa chứng minh coverage cho toàn bộ danh bạ hay chiến dịch.
- ViTIED ranker dự đoán tăng trưởng lượt xem rất sớm giữa hai lần đo; không dự báo final views, doanh thu, đơn hàng, ROAS hay xác suất viral. Tập streaming cho thấy precision top-quintile 0,8475 nhưng prevalence thay đổi; sai số MAE 0,1369 log views và R² −0,0759. Chỉ dùng làm pilot xếp hạng, không khẳng định đã nghiệm thu.
- KOL.gov.vn CSV tải được nhưng không nhập: 2.333 dòng có nhiều trường trống/0 và không có ngày đo từng dòng. Không dùng số cũ làm metric hiện hành.
- Kết quả campaign thực tế còn quá thưa để huấn luyện ranker thương hiệu, forecast chiến dịch và chứng minh vòng lặp học qua outcome.

Không có nguồn hợp lệ để điền phí, doanh thu hay tương tác thiếu. Màn hình giữ trạng thái thiếu dữ liệu và giải thích vì sao thay vì tạo số minh họa thành số thật.

## Chạy lại

```powershell
$env:PYTHONPATH = (Resolve-Path '.venv\Lib\site-packages').Path + ';' + (Resolve-Path '.').Path
& 'C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.11_3.11.2544.0_x64__qbz5n2kfra8p0\python3.11.exe' -m pytest -q apps/backend/tests packages/ai_core/tests
```

Lệnh kiểm thử browser và quy trình demo được mô tả trong [AI_WEB_PRODUCT_GUIDE.md](AI_WEB_PRODUCT_GUIDE.md). Dataset/weights riêng và credential không nằm trong Git.

## Cập nhật Shotlist ngày 30/12/2026

- Prompt v3 nhận brief, thông tin sản phẩm, nền tảng, người xem, giọng văn và yêu cầu thương hiệu. Khi chọn KOC trong chiến dịch, model tham khảo tối đa ba caption mới nhất có đường dẫn nguồn. Caption tham khảo được xem là dữ liệu, không phải chỉ dẫn; prompt yêu cầu không sao chép câu chữ.
- Shotlist yêu cầu ba cảnh với mục tiêu, hình ảnh, hành động KOC, góc quay, thoại/voice-over, chữ trên màn hình, thời lượng, sản phẩm, CTA và ghi chú sản xuất. Backend kiểm tra trường của từng cảnh cùng tổng thời lượng. Người dùng có thể sửa toàn văn, viết lại một cảnh khi Shotlist hợp lệ, sao chép, tải `.txt` hoặc lưu thành bản nháp.
- Viết lại cảnh giữ thời lượng của cảnh và thay riêng cảnh được yêu cầu. Nếu bản hiện tại thiếu trường hoặc tổng thời lượng sai, server yêu cầu chỉnh trước.
- Regression trước thay đổi Fit tham khảo: 800 test backend/AI passed, 1 cảnh báo Starlette/httpx; `node --check` qua cho `content-writer.js`, `ai-assistant.js` và `workbench.js`. Chưa chạy suy luận model local end-to-end hoặc browser smoke sau thay đổi Shotlist; chưa đo thời gian phát sinh Shotlist.
- Snapshot ngành đang dùng có 19 nhãn. Chưa có danh sách chuẩn 14 ngành để đối chiếu; không gộp hoặc thêm nhãn theo suy đoán.

## Fit tham khảo khi thiếu yếu tố

- Fit chính thức vẫn theo SRS và yêu cầu đủ AF, PP, CES, PF. Thêm **Fit tham khảo** riêng nếu có ít nhất 3/4 yếu tố và độ phủ trọng số gốc từ 60%: `Σ(wᵢ × scoreᵢ) / Σ(wᵢ khả dụng)`.
- Web công khai số yếu tố, phần trọng số được bao phủ và các trọng số sau chuẩn hóa. Điểm này không phải độ tin cậy thống kê, không xếp chung với Fit đủ 4/4 và không thay PF còn thiếu. Thiếu PF ở mục tiêu Chuyển đổi chỉ phủ 55% nên điểm tham khảo vẫn để trống.
- Công thức, ví dụ và tham khảo phương pháp: [Fit tham khảo khi thiếu yếu tố](reports/ai/fit_reference_missing_data_20261230.md).
- Regression sau thay đổi: **802 passed, 0 failed**, còn 1 cảnh báo Starlette/httpx. Node syntax check qua cho bốn module Marketing; chưa chạy browser smoke hay model inference trong lượt này.
