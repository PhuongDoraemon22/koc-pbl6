# KOC.AI Web

Suite tiếng Việt có trợ lý trong Khám phá KOC, hồ sơ, Kịch bản, Nội dung và Kết quả của Marketing. Mỗi trợ lý mở theo nhu cầu, giải thích căn cứ và không tự đổi hồ sơ, shortlist hoặc quyết định duyệt. Admin hệ thống có khu vực riêng để kiểm tra nguồn và duyệt dữ liệu KOC. Xem [AI_IMPLEMENTATION.md](../../docs/AI_IMPLEMENTATION.md) để cài đặt và xem giới hạn từng chức năng.

Giao diện dùng phong cách clay mềm theo bộ ảnh tham chiếu: nền pastel, thẻ bo tròn, bóng khuếch tán, sidebar và bố cục theo lưới. Ba sắc thái gồm **Tím pastel**, **Xanh kem** và **Xanh đêm**; lựa chọn được lưu trong `koc-theme` trên trình duyệt.

Nút bo mềm, mặt cong nhẹ, viền sáng và bóng tiếp xúc khuếch tán; các trạng thái di chuột/nhấn giữ cảm giác vật liệu nổi. Biểu đồ vòng dùng các múi SVG có chuyển sắc, cạnh nổi và khe phân cách; biểu đồ cột có thân cong, vạch giá trị và bảng màu theo giao diện. Icon sidebar có bóng và ánh sáng SVG, bỏ khung vuông riêng; icon trên thẻ số liệu lớn hơn và đồng bộ theo từng bảng màu. Khung làm việc giới hạn 1680 px để giữ tỷ lệ trên màn hình rộng. Kệ chiến dịch giữ sách, gáy, mặt kệ và bóng đổ. Trang chủ giữ đủ bốn cảnh theo cuộn, parallax, album cuối hành trình và xưởng ý tưởng; ba thẻ người thật chuyển thành thẻ biểu tượng clay di chuyển xuyên suốt câu chuyện. Ngôi sao mở hộp bất ngờ với gợi ý sáng tạo cục bộ. Không tự phát âm thanh.

Trang đăng nhập dùng một nhân vật được chọn trên vòm và bệ nổi, bên cạnh khung biểu mẫu có thanh chuyển đăng nhập/đăng ký và lối kích hoạt lời mời. Trang đăng ký có thanh bốn bước dọc bên trái, biểu mẫu riêng bên phải; trên điện thoại tiến trình chuyển thành hàng ngang. Avatar dùng chân dung mở mắt riêng. Chọn nhân vật đồng hành qua `koc-web-character`; chỉ đổi phần minh họa, không sửa hồ sơ hoặc suy luận giới tính. Khi chưa chọn, sắc thái xanh đêm dùng nhân vật nam. Chế độ giảm chuyển động vẫn đọc đủ nội dung.

Tổng quan Admin hệ thống có biểu đồ đăng ký bảy ngày, trạng thái doanh nghiệp, vai trò người dùng và sơ đồ xét duyệt. Quản lý Marketing có phân bố chiến dịch, ngân sách/cam kết, sơ đồ triển khai và lịch Gantt. Quản trị doanh nghiệp có thêm phân bổ ngân sách theo thương hiệu và đội ngũ. Số liệu lấy bằng các API GET hiện có, ghi rõ phạm vi danh sách; thiếu dữ liệu thì hiện trạng thái trống hoặc thông báo tải lỗi, không tạo số liệu mẫu trong sản phẩm.

Web dùng Jinja2, CSS và JavaScript, được FastAPI phục vụ như trước. Các API, dữ liệu, phân quyền, cookie và CSRF giữ nguyên. Mobile Kivy có giao diện và tài nguyên riêng; thay đổi web không yêu cầu migration hay cập nhật mobile.

Phần tải dữ liệu được tối ưu trong web: các lượt GET trùng đang chạy dùng chung request; một số mô hình đọc (`operations`, danh mục, workbench, manual/workflow) được giữ tối đa 15 giây trong bộ nhớ của trang, giới hạn 24 mục và sao chép trước khi dùng. Không lưu dữ liệu tài khoản vào localStorage. Mọi lệnh ghi, lỗi 401/403, thao tác cập nhật và quay lại cửa sổ đều xoá bộ nhớ tạm; lỗi và sức khỏe hệ thống không được tái sử dụng. CSRF, cookie và kiểm tra quyền ở máy chủ không đổi. Nút cập nhật vẫn lấy dữ liệu mới.

Các trang quản lý tải danh mục và dữ liệu nghiệp vụ song song; danh sách chiến dịch và tổng hợp ngân sách cũng tải song song. Hồ sơ KOC và nghiệp vụ chiến dịch tải song song khi độc lập. Đổi ba tab duyệt chiến dịch chỉ đổi phần nội dung từ cùng hồ sơ đã tải, giữ nguyên hàng tab và vị trí focus; đổi chiến dịch/cập nhật vẫn tải lại. Trang tài khoản Marketing dùng hồ sơ đã có, bỏ lượt tải workbench không cần thiết. Báo cáo tuần bỏ tải dữ liệu manual không dùng. Trang chủ thêm ba lối vào đăng ký, đăng nhập và kích hoạt lời mời; canvas xưởng ý tưởng khởi tạo khi trình duyệt rảnh để ưu tiên nội dung đầu trang. Thời gian trả lời dịch vụ xác thực và database vẫn phụ thuộc API hiện có.

Khi mở tổng quan, web khởi động các yêu cầu tổng quan/operations/danh mục cần thiết cùng lúc với yêu cầu dashboard, không chờ nối tiếp. Chỉ áp dụng cho không gian đã kích hoạt; hồ sơ đang onboarding không tải trước dữ liệu nghiệp vụ. Tổng quan Marketing cũng dùng chính sách bộ nhớ tạm 15 giây. Đổi tab duyệt sau khi dữ liệu quá 15 giây sẽ tải lại để tránh dùng hồ sơ cũ quá lâu.

## Tổ chức giao diện

- `templates/base.html`: tải các CSS nghiệp vụ, tiếp theo là `clay.css`, `clay-experience.css` và `clay-pages.css`; block `theme_styles` dành cho stylesheet riêng của trang tài khoản. Font Be Vietnam Pro và Nunito được lưu cục bộ trong `static/fonts/`.
- `templates/shared/clay_filters.html`: bộ lọc SVG dùng chung để tạo ánh sáng và bóng cho icon, giữ hệ biểu tượng Lucide hiện có.
- `static/css/clay.css`: bảng màu, bề mặt, typography, sidebar, biểu mẫu, bảng, hộp thoại và các breakpoint.
- `static/css/clay-experience.css`: nút nổi, nhân vật, khung tài khoản, bề mặt trang chủ và hộp bất ngờ; giữ hình học gốc của kệ.
- `static/css/clay-controls.css`: vật liệu nút clay dùng chung, nạp sau CSS riêng của trang. Mặt cong, cạnh dưới 3–4 px, bóng tiếp xúc và bóng lượn bên trong; rê chuột nâng 2 px, nhấn lún 3 px. Áp dụng cho nút chính/phụ, nút tròn, tab, sidebar đang chọn và trang tài khoản. Chuyển động chỉ dùng khi tương tác; tôn trọng giảm chuyển động, không thêm vòng lặp JavaScript hay ảnh nút.
- `static/css/clay-illustrations.css`: bố trí sáu minh họa được tạo sẵn. Thẻ đầu trang chức năng có nền pastel theo cảnh, nhãn nhỏ, tiêu đề và mô tả, nhóm nút bên trái, vùng vòm cho ảnh bên phải; trên điện thoại, nhóm nút nằm dưới để giữ đủ chỗ cho chữ. Các trang Nội dung, Hợp tác, KOC, Kết quả và Nhân sự có mô tả ngắn về thao tác hiện có. Thẻ chức năng ở trang công khai căn giữa ảnh trên cùng một vùng cao, số thứ tự nằm ở góc. Dùng màu giao diện hiện có; các quy tắc thẻ đầu trang chỉ áp dụng cho `.clay-illustrated-heading`, không đổi khung chào, hình và thẻ ở trang chủ các vai trò hoặc vật liệu chung của thẻ/nút/biểu đồ.
- `static/css/marketing-welcome.css`: khung chào nổi bật của Marketing, nền theo nhịp và bảng màu, phông vòm sau nhân vật, ngày dạng thẻ và phân cấp lời chào/tên tài khoản. Trên điện thoại, nhóm chọn nhịp trải hết chiều rộng để giữ chữ và nhân vật tách nhau. Dùng ảnh nhân vật hiện có, không thêm ảnh nền hoặc request API.
- `static/css/clay-pages.css`: avatar chân dung, menu tài khoản, các trang chức năng, bố cục trang chủ và biểu đồ theo vai trò; Nunito cho tiêu đề, nút và số liệu, Be Vietnam Pro cho nội dung. Bản xanh đêm dùng sidebar navy và bề mặt xanh phủ sương theo ảnh tham chiếu.
- `static/css/report-visuals.css`: lưới, khoảng cách và biểu đồ chi phí/doanh thu/phễu dùng chung cho các role. Các quy tắc này đã được tách khỏi CSS chỉ nạp cho Marketing để trang quản lý và doanh nghiệp không mất bố cục.
- `static/css/auth-studio.css`, `templates/shared/auth_showcase.html`, `register_steps.html`: bố cục đăng nhập/đăng ký riêng, tiến trình bốn bước và minh họa. Các quy tắc bố cục tài khoản cũ đã được gỡ khỏi stylesheet clay chung.
- `static/js/clay-shell.js`: đổi sắc thái, menu thu gọn của Marketing và thao tác bàn phím. Thanh trên cùng được thu gọn, bỏ nhãn tiêu đề lặp để giữ một tiêu đề chính trong nội dung. Không gọi API.
- `static/js/clay-experience.js`: chọn nhân vật, chuyển động nhẹ ở trang tài khoản và hộp bất ngờ; không gọi API.
- `templates/shared/marketing_shell.html`: sidebar Marketing với lối vào chiến dịch, KOC, hợp tác, nội dung, kết quả và hộp công cụ.
- `templates/workspace.html`: khung quản lý Marketing, quản trị doanh nghiệp và Admin hệ thống; giữ menu theo quyền.
- `static/js/marketing/home.js`: sắp xếp các số liệu API hiện có thành thẻ tổng quan, biểu đồ phân bố giai đoạn, kết quả thực tế, công việc, lịch và chiến dịch. Thiếu dữ liệu kết quả thì hiển thị trạng thái trống.
- `static/js/role-overview.js`, `static/js/clay-charts.js`: tổng quan riêng theo vai trò, biểu đồ cột/vòng/ngân sách, sơ đồ và điều hướng đến chức năng được cấp quyền. Chỉ đọc `/api/v1/operations` và `/api/v1/studio/portfolio`, không đổi endpoint hay hợp đồng dữ liệu.
- `templates/home.html`, `shared/home_story.html`, `static/js/home.js`: hành trình bốn cảnh dùng GSAP/ScrollTrigger cục bộ, sau đó là chức năng, các bước đăng ký, xưởng ý tưởng và bốn vai trò.
- `templates/auth/`: đăng nhập, đăng ký, kích hoạt và thông báo tài khoản; giữ nguyên trường biểu mẫu và endpoint.

Các stylesheet nghiệp vụ tiếp tục quy định cấu trúc từng màn hình; viền và bóng được chuyển sang các token clay dùng chung. Cấu trúc dữ liệu và thao tác nghiệp vụ nằm trong các module JavaScript hiện có.

## Tài nguyên

- Minh họa 3D: [ảnh](static/images/clay-creator-v1.png) và [prompt, nguồn tạo](static/images/clay-creator-v1.prompt.md). Chỉ dùng trang trí.
- Nhân vật nam: [ảnh](static/images/clay-creator-male-v1.png) và [prompt](static/images/clay-creator-male-v1.prompt.md), tạo bằng imagegen tích hợp.
- Avatar nam/nữ: [ảnh nền trong suốt](static/images/clay-avatar-pair-v1.png) và [prompt cuối, nguồn tham chiếu](static/images/clay-avatar-pair-v1.prompt.md), tạo bằng imagegen tích hợp.
- Bộ 6 minh họa clay 3D: [ảnh PNG/WebP và vị trí sử dụng](static/images/clay-scenes/README.md), [prompt đầy đủ](static/images/clay-scenes/prompts-v1.json). Bổ sung vào trang chủ, dữ liệu AI, kho/khám phá KOC, kệ chiến dịch, nội dung, kết quả, hợp tác và nhân sự; dùng WebP 512 px nền trong suốt, PNG dự phòng và bố cục thích ứng từ 320 px.
- Font: `static/fonts/BeVietnamPro-{Regular,Medium,SemiBold,Bold}.ttf`, đủ trọng lượng 400/500/600/700 và glyph tiếng Việt, kèm `OFL.txt`. Nguồn: [Google Fonts, Be Vietnam Pro](https://github.com/google/fonts/tree/main/ofl/bevietnampro).
- Font tiêu đề/nút: `static/fonts/Nunito-Variable.ttf`, kèm `Nunito-OFL.txt`; có đủ dấu tiếng Việt và trục trọng lượng biến thiên. Nguồn: [Google Fonts, Nunito](https://github.com/google/fonts/tree/main/ofl/nunito).
- Ảnh và video cảm hứng giữ nguồn tại [PHOTO_CREDITS.md](static/images/PHOTO_CREDITS.md).
- Xưởng ý tưởng giữ chức năng chỉnh nội dung, ba phong cách, dấu ấn và tải PNG 1080 × 1080. Không lưu dữ liệu vào Supabase.

## Chạy và kiểm tra

Chạy từ thư mục gốc dự án:

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
.\.venv\Scripts\python.exe -m apps.web.tests.clay_ui_qa
.\.venv\Scripts\python.exe -m apps.web.tests.auth_studio_qa
.\.venv\Scripts\python.exe -m apps.web.tests.home_experience_qa
.\.venv\Scripts\python.exe -m apps.web.tests.role_page_audit
.\.venv\Scripts\python.exe -m pytest apps/web/tests/test_web_fonts.py
node --test apps/web/tests/role_overview.test.mjs
node --test apps/web/tests/api_reads.test.mjs
```

Bộ kiểm tra giao diện dùng FastAPI thật với fixture và PostgreSQL tạm, không kết nối Supabase hoặc gửi email. Kiểm tra trang công khai, biểu mẫu, đăng nhập, bốn vai trò, các khu vực Marketing, chuyển sắc thái, ghi nhớ lựa chọn, menu trên màn hình nhỏ và tràn ngang từ 320 đến 1920 px. Mặc định không chụp/lưu ảnh kiểm thử và không tạo thư viện ảnh, kể cả khi lỗi bố cục; vẫn chạy kiểm tra và xuất báo cáo JSON nhỏ. `tests/artifacts.py` áp dụng chính sách này cả với các bộ kiểm tra trình duyệt cũ được gọi từ bộ web. Chỉ khi chủ động đặt `KOC_WEB_QA_SCREENSHOTS=1` mới lưu ảnh. Báo cáo ghi `screenshots_saved` để phân biệt số bố cục đã kiểm tra với số ảnh đã lưu.

`role_page_audit` duyệt từng mục menu của Marketing, quản lý Marketing, quản trị doanh nghiệp và Admin hệ thống; thêm các tab nghiệp vụ, hồ sơ KOC và những biểu mẫu mở được trong fixture. Bốn cấu hình là 1440 px/tím, 1024 px/xanh kem, 390 px/tím và 320 px/xanh đêm. Kiểm tra ảnh lỗi, nội dung bị cắt, tràn ngang, nút/ô nhập chồng nhau, khoảng cách tab duyệt với tiêu đề, hộp thoại vượt khung, lỗi JavaScript và API; chờ chuyển màu hoàn tất trước khi chụp. Có kiểm tra ba tab duyệt ở cả hai role, ghi thời gian và xác nhận không phát sinh request khi chỉ đổi tab. Nút ghim đè lên ảnh cảm hứng là bố cục có chủ đích, được loại khỏi phép kiểm tra va chạm. Báo cáo và thư viện ảnh có bộ lọc role/trang/kích thước/bảng màu tại `test-results/clay-audit/report.json` và `index.html`. Dữ liệu trống và đã có bản ghi phụ thuộc fixture; bộ này không khẳng định bao phủ mọi trạng thái nghiệp vụ hoặc dữ liệu thực tế. Đăng nhập/đăng ký có bộ kiểm tra riêng gồm 30 bố cục ở cả ba bảng màu.

Các bộ kiểm tra cũ so sánh màu, viền và bóng với prototype là tài liệu cho giao diện trước. Kiểm tra cấu trúc và luồng nghiệp vụ vẫn sử dụng được, chẳng hạn `apps.backend.scripts.campaign_layout_qa` và `apps.backend.scripts.ai_dataset_qa`.

Hồi quy khoảng cách trong `role_page_audit` đo thêm: nút hỏi cách bản chụp hồ sơ, bảng cách bộ chọn chiến dịch, hai khung báo cáo cách nhau, biểu mẫu giấy tờ và ô tìm kiếm cách bảng tối thiểu 20 px. Ô loại mẫu được gom cùng nhãn ngành và căn giữa theo ô chọn, sai số cho phép 2 px. Chạy `main(populated=True, only={...}, output_dir=Path('test-results/spacing-regression'))` để kiểm tra hồ sơ có lịch sử duyệt và dataset đã có 25 mẫu. Lịch sử duyệt trong chế độ này là fixture chỉ đọc; dataset tạo/lưu chỉ trong PostgreSQL tạm, không kết nối Supabase hoặc dùng để train. Chế độ mặc định vẫn rà trạng thái theo fixture thông thường.

Giao diện mặc định bằng **tiếng Việt**, HTML dùng UTF-8 và `lang="vi"`. Mã role, enum, trường API và database vẫn bằng tiếng Anh; ngày, số và tiền định dạng theo `vi-VN`, giờ Việt Nam.

