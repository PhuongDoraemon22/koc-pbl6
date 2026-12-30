# Fit tham khảo khi thiếu yếu tố — 30/12/2026

## Quyết định thiết kế

Giữ nguyên Fit chính thức của SRS: Fit chỉ có khi đủ AF, PP, CES và PF; không thay trọng số gốc. Bổ sung một chỉ số phụ **Fit tham khảo** để người dùng vẫn có số đối chiếu khi thiếu một thành phần, mà không trình bày điểm đó như Fit đầy đủ.

## Công thức

Với mục tiêu có trọng số gốc `w_i`, điểm hợp lệ `s_i` và tập yếu tố đang có dữ liệu `O`:

```text
coverage = Σ(i ∈ O) w_i
Fit_tham_khao = Σ(i ∈ O) (w_i × s_i) / coverage
```

Web chỉ hiện điểm tham khảo khi có ít nhất 3/4 yếu tố và `coverage >= 0,60`. UI hiển thị số yếu tố, trọng số gốc được bao phủ, yếu tố còn thiếu và trọng số đã chuẩn hóa lại. Đây không phải độ tin cậy thống kê.

Ví dụ thiếu PF theo trọng số Cân bằng: AF=80, PP=60, CES=100. Trọng số gốc được bao phủ là 0,30+0,25+0,25=0,80; Fit tham khảo bằng `(0,30×80 + 0,25×60 + 0,25×100)/0,80 = 80`. Trọng số hiển thị sau chuẩn hóa là AF 37,5%, PP 31,25%, CES 31,25%. Fit chính thức vẫn trống.

Khi mục tiêu là Chuyển đổi, thiếu PF chỉ bao phủ 55% trọng số gốc vì PF chiếm 45%; ngưỡng 60% khiến hệ thống không hiện Fit tham khảo. Người dùng vẫn thấy lý do thiếu.

## Phạm vi diễn giải

- Không thay đổi công thức (3.10) hoặc các trọng số SRS: Cân bằng 30/25/25/20; Nhận biết 40/15/20/25; Cân nhắc 15/30/35/20; Chuyển đổi 15/20/20/45; Duy trì 10/40/25/25.
- `Fit` chính thức vẫn bắt buộc đủ bốn yếu tố. `Fit tham khảo` mang nhãn riêng, không được dùng thay cho Fit trong phê duyệt hoặc để xếp hạng chung với hồ sơ đủ 4/4.
- Chỉ số phụ không tạo dữ liệu PF và không chứng minh độ chính xác cao hơn. PF vẫn cần dữ liệu outcome/forecast đủ điều kiện. Tính lại tỷ trọng trên thành phần có sẵn là thay đổi cách tổng hợp, cần ghi rõ trước khi báo cáo.
- Snapshot 16 hồ sơ demo gần nhất có AF 15/16, PP 16/16 và CES 15/16; theo các tỷ lệ biên, ít nhất 14/16 hồ sơ có đồng thời cả ba thành phần. Do PF đang 0/16, nhóm này có thể nhận Fit tham khảo cho các mục tiêu có độ phủ trọng số từ 60%, nếu các điểm được tính lại từ cùng snapshot.

## Kiểm tra mã

Đã thêm kiểm thử cho Fit Cân bằng tham khảo 3/4, chặn Chuyển đổi ở coverage 55%, và bảo đảm khi đủ 4/4 hệ thống báo Fit chính thức sẵn sàng thay vì tạo điểm tham khảo riêng. Regression backend/AI ngày 30/12/2026: **802 passed, 0 failed**, còn 1 cảnh báo deprecation Starlette/httpx.

## Tài liệu phương pháp

- OECD/JRC, *Handbook on Constructing Composite Indicators: Methodology and User Guide* (2008): nêu cần có khung lý thuyết, xử lý dữ liệu thiếu minh bạch và kiểm tra độ nhạy của lựa chọn trọng số/tổng hợp. [OECD PDF](https://www.oecd.org/content/dam/oecd/en/publications/reports/2008/08/handbook-on-constructing-composite-indicators-methodology-and-user-guide_g1gh9301/9789264043466-en.pdf)
- European Commission, Knowledge4Policy, *Step 3: Imputation of missing data*: cảnh báo dữ liệu thiếu làm giảm độ tin cậy và có thể làm lệch thứ hạng; cách xử lý phải dựa trên giả định rõ. [European Commission](https://knowledge-for-policy.ec.europa.eu/composite-indicators/toolkit_en/navigation-page/10-step-guide_en/step-3-imputation-missing-data_en)
- European Commission, Knowledge4Policy, *Step 6: Weighting*: trọng số ảnh hưởng đáng kể đến kết quả tổng hợp; cần giải thích căn cứ của chúng. [European Commission](https://knowledge-for-policy.ec.europa.eu/composite-indicators/toolkit_en/navigation-page/10-step-guide_en/step-6-weighting_en)
