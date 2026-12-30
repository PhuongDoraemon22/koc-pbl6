# KOC.AI Mobile

App Python/Kivy 2.3.1, giao diện tiếng Việt, dùng chung FastAPI và Supabase với web. Không phải một webview và không có database/backend riêng.

Giao diện mobile dùng cùng phong cách clay tím pastel mặc định của web: nền tím nhạt, thẻ kem bo tròn, bóng mềm, ô nhập lõm và nút tím nổi. Font Be Vietnam Pro/Nunito và nhân vật clay được đóng gói từ tài nguyên web sẵn có. Màn đăng nhập, chiến dịch/chi tiết, KOC, biểu mẫu, phê duyệt, hợp đồng, hộp thư, tài khoản và thanh điều hướng được bố trí cho màn hình dọc; các chức năng mobile đã đồng bộ từ bản koc-platform-v2, dùng API web hiện có; không sửa backend, database, SQL hoặc cấu hình .env. Cấu hình máy chủ vẫn mở qua biểu tượng bánh răng ở màn đăng nhập.

Các chức năng ở bản nguồn chưa có vẫn chưa được bổ sung: quản trị nhân viên/hệ thống, đăng ký/khôi phục/đổi mật khẩu, push/đánh dấu đã đọc, lưu phiên bền và dữ liệu offline. Chưa build APK hoặc kiểm thử Android/iOS thật.

## Chạy trên Windows

Từ thư mục gốc dự án, dùng Python 3.11 trở lên:

```powershell
.\.venv\Scripts\python.exe -m pip install -r apps/mobile/requirements.txt
.\.venv\Scripts\python.exe apps/mobile/main.py
```

Backend cần đang chạy tại `http://127.0.0.1:8000`. Nếu chưa chạy, mở một terminal khác:

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Dùng lệnh chạy mặc định ở trên để kết nối backend trên máy này. `https://api.example.org` ở ví dụ bên dưới chỉ là địa chỉ minh họa, không phải máy chủ của dự án.

Nếu pip gặp lỗi chứng chỉ trong mạng hiện tại, thêm `--use-feature=truststore` để dùng kho chứng chỉ hệ điều hành; không tắt xác minh TLS. Có thể dùng virtualenv riêng cho mobile và cài cùng `requirements.txt`.

Đổi máy chủ qua biểu tượng bánh răng ở màn đăng nhập, hoặc:

```powershell
.\.venv\Scripts\python.exe apps/mobile/main.py --api-url https://api.example.org
```

## Phạm vi MVP hiện tại

- Đăng nhập bằng tài khoản đang có trên web; ẩn/hiện mật khẩu, thông báo lỗi, đăng xuất.
- Marketing: danh sách từ API có tìm/lọc trạng thái/lọc mình phụ trách/phân trang 12 dòng.
- Quản lý Marketing/Quản trị doanh nghiệp: danh mục được phép xem từ API portfolio, lọc và phân trang ở client cho bản MVP.
- Thanh dưới có Chiến dịch, KOC, Hộp thư và Tài khoản cho thành viên doanh nghiệp đang hoạt động. Chi tiết chiến dịch có 10 tab: Tổng quan, KOC, Hợp đồng, Hồ sơ, Ngân sách, Thanh toán, Kế hoạch, Công việc, Nội dung và Kết quả. Thanh tab cuộn ngang và đưa mục đang chọn vào vùng nhìn thấy.
- Kho KOC: tìm tên/@username/ngành hàng, lọc nền tảng/ngành/khu vực/giá tham khảo/ER nguồn, sắp xếp và phân trang 12 mục qua API. Xem hồ sơ, lịch sử hợp tác và rủi ro có trong doanh nghiệp; không sinh KOC hay điểm AI giả.
- Marketing phụ trách mở chiến dịch → KOC để thêm/cập nhật nhóm Chính/Dự phòng/Rủi ro và ghi chú; gỡ KOC khi chưa có hợp đồng/thanh toán/nội dung liên quan. Người duyệt có thể xem, không sửa shortlist.
- Giá theo chiến dịch: ghi nhận KOC báo giá hoặc doanh nghiệp đề nghị, xem lịch sử và chốt giá trong ngân sách. Đề nghị giá mới bỏ giá chốt cũ như API web; không sửa giá tham khảo của hồ sơ toàn kho.
- Hợp đồng: soạn/sửa bản nháp, nội dung bàn giao, kênh/thời hạn sử dụng, độc quyền và liên kết HTTPS; ghi nhận đã gửi/đã ký, đưa về bản nháp hoặc hủy theo trạng thái API. Hợp đồng đã ký không sửa; các khoản thanh toán đang xử lý bảo vệ nhóm/giá. Không tự gửi email hoặc ký điện tử. Xem [hướng dẫn KOC mobile](docs/MOBILE_KOC.md).
- Marketing đang hoạt động: tạo chiến dịch bằng form 4 bước; chủ chiến dịch sửa toàn bộ khi còn `draft`. Giữ phân bổ/dự phòng cũ mặc định; chỉ thay khi bật cập nhật phân bổ.
- Marketing phụ trách: thêm/sửa công việc và mốc, cập nhật hoàn thành; người Marketing được giao việc có thể cập nhật tiến độ công việc của mình.
- Nội dung: tạo/sửa tiêu đề, KOC phụ trách, nền tảng, brief, caption, liên kết HTTPS và lịch đăng; nộp kiểm tra/xác nhận đã đăng theo trạng thái API cho phép. Không sửa bài đã đăng; lưu thay đổi nội dung cần kiểm tra lại như web.
- Kết quả: nhập bản đo toàn chiến dịch hoặc theo KOC, kỳ đo, nguồn, lượt xem/tương tác/nhấp/đơn hàng, doanh thu/chi phí và phương pháp quy nguồn. Số chưa biết để trống, không tự điền 0; các bản đo hiển thị riêng, không cộng dồn kỳ trùng nhau.
- Hồ sơ: xem trước và gửi/rút hồ sơ; xem bản chụp đã gửi, SLA và lịch sử quyết định; Quản lý Marketing/Quản trị doanh nghiệp duyệt, từ chối hoặc yêu cầu sửa theo cấp/ủy quyền còn hiệu lực. Không tự duyệt; kiểm tra kế hoạch có khác bản đã gửi.
- Ngân sách: tạo/rút đề nghị bổ sung hoặc chuyển dự phòng; người có quyền duyệt/từ chối và xem lý do phản hồi. Không tự duyệt đề nghị của mình.
- Thanh toán: tạo đợt chi, gửi duyệt, duyệt/từ chối, gửi lại và xác nhận đã chi theo điều kiện hợp đồng/nội dung/tuân thủ của API. App ghi nhận trạng thái, không chuyển tiền. Khoản dưới ngưỡng xử lý theo chính sách hiện có.
- Quyết định không được chọn sẵn; người dùng kiểm tra hồ sơ/số tiền và xác nhận trước khi gửi. Từ chối/yêu cầu sửa cần lý do ít nhất 3 ký tự trên mobile. Đổi lựa chọn/lý do hoặc tải lại sau xung đột sẽ bỏ xác nhận cũ.
- Quản trị nhân viên/hệ thống vẫn thực hiện trên web; chiến dịch đã đóng chỉ đọc trên mobile. Xem [hướng dẫn phê duyệt mobile](docs/MOBILE_APPROVALS.md).
- Hộp thư thông báo trong ứng dụng; chưa có push hoặc đánh dấu đã đọc.
- Tài khoản: thông tin vai trò, trạng thái và máy chủ; tài khoản Admin hệ thống hoặc chưa thuộc doanh nghiệp không được API cấp quyền xem chiến dịch.
- Có tải/rỗng/lỗi/thử lại, quay lại danh sách, xử lý hết phiên và xóa dữ liệu riêng khi đăng xuất.

Minh họa studio ở đăng nhập và danh sách chiến dịch chỉ là đồ họa trang trí, không phải KOC hay kết quả chiến dịch. Font Be Vietnam Pro hỗ trợ tiếng Việt; asset và giấy phép nằm trong `koc_ai_mobile/assets/`.

## Phiên và dữ liệu

Mobile gọi API bằng session cookie mã hóa và CSRF như web, không nhận service key Supabase. Cookie, mật khẩu, danh sách và chi tiết **không lưu xuống file**. Phiên duy trì trong quá trình app còn chạy/khi tạm nghỉ; mở lại sau khi đóng hoặc hệ điều hành kết thúc app thì đăng nhập lại. Chưa triển khai lưu phiên bền bằng Android Keystore/iOS Keychain.

Đăng xuất lỗi mạng vẫn xóa phiên và dữ liệu trên thiết bị, nhưng không báo sai rằng máy chủ đã thu hồi phiên thành công. Không dùng dữ liệu giả khi mất mạng. Biểu mẫu và bản chụp đang xem bị xóa khi đăng xuất/hết phiên hoặc đóng app.

Không thêm/sửa database hoặc SQL cho mobile. Các thao tác dùng API sẵn có của web (`006`, `008`, `012`, `014`); nếu backend chưa bật nghiệp vụ tương ứng, app hiển thị lỗi từ API, không tự chạy migration. Không chạy `002`, không bundle `.env`, tài khoản demo, service key hoặc dữ liệu train vào app. Kivy file logging bị tắt trong entrypoint.

Biểu mẫu chỉ giữ trong RAM. Nút Hủy/Back cảnh báo khi có dữ liệu đang nhập. Lưu có kiểm tra phiên bản chiến dịch; lỗi 409 giữ phần nhập và yêu cầu tải bản mới, đối chiếu giá trị trên máy chủ trước khi tự bấm lưu lại. Khi mất phản hồi sau lưu, giữ nguyên yêu cầu và mã thao tác để thử xác nhận lại, tránh thêm trùng công việc/nội dung/bản đo. Sau lưu thành công, tải lại dữ liệu; lỗi tải lại không gửi lại thao tác ghi. Hết phiên hoặc đóng app xóa biểu mẫu.

## Điện thoại và Android Emulator

`127.0.0.1` trên điện thoại/emulator là chính thiết bị đó, không phải máy Windows. Với Android Emulator, máy chủ được truy cập qua `10.0.2.2` theo [tài liệu Android](https://developer.android.com/studio/run/emulator-networking-address); với điện thoại thật, dùng IP LAN của máy chạy backend.

Chỉ khi thử trên mạng phát triển tin cậy, thêm host tương ứng vào **`.env` của backend**, ví dụ:

```dotenv
ALLOWED_HOSTS=10.0.2.2,192.168.1.10
```

Chạy backend lắng nghe trên LAN bằng `--host 0.0.0.0`, kiểm tra firewall/cùng mạng, sau đó đặt địa chỉ API ở app. Không dùng `0.0.0.0` làm địa chỉ kết nối của điện thoại. HTTP ngoài localhost cần bật **Cho phép HTTP khi phát triển** hoặc dùng `--allow-http`; không đăng nhập qua HTTP trên mạng không tin cậy. Môi trường triển khai phải dùng HTTPS và `COOKIE_SECURE=true`.

Backend mặc định vẫn chỉ chấp nhận localhost/Public URL hiện có; mobile không tự mở cổng hay đổi `.env` của bạn.

## Đóng gói Android

Đã có `buildozer.spec`, **chưa build APK hoặc kiểm thử trên máy Android/iOS**. Phần được nghiệm thu hiện tại là native Kivy trên Windows và API dùng chung.

Theo [hướng dẫn Buildozer](https://buildozer.readthedocs.io/en/latest/installation/), Windows cần WSL2 để build Android; nên build trên filesystem Linux. Cài toolchain theo tài liệu chính thức, rồi trong thư mục mobile trên Linux:

```bash
buildozer android debug
```

Spec chỉ bundle thư mục mobile, font/ảnh/icon cần thiết và thư viện client. Không có credential/backend/AI. Bước sau cần kiểm tra APK, bàn phím, nút Back, DPI, pause/resume, TLS và kết nối trên thiết bị thật. Không coi cấu hình Buildozer là bằng chứng app đã chạy trên điện thoại. Xem thêm [đóng gói Android của Kivy](https://kivy.org/doc/stable/guide/packaging-android.html).

## Cấu trúc

```text
apps/mobile/
  main.py                  Entry chạy desktop/Buildozer
  requirements.txt         Chỉ thư viện runtime mobile
  buildozer.spec            Cấu hình đóng gói Android, chưa build
  koc_ai_mobile/
    app.py                  Điều hướng, tác vụ mạng và vòng đời app
    config.py               Địa chỉ API và chính sách HTTPS
    screens/                Đăng nhập, danh sách, chi tiết, tài khoản/hộp thư
    services/api_client.py  Cookie/CSRF, lỗi mạng và hợp đồng API
    state/models.py         Trạng thái trong RAM, nhãn/ngày/tiền tiếng Việt
    state/editing.py        Biểu mẫu/kiểm tra dữ liệu, quyền hiển thị, không phụ thuộc backend
    state/reviewing.py      Quyền/cấp duyệt, điều kiện thanh toán và xác nhận thao tác
    state/collaboration.py Tìm KOC, quyền shortlist/giá/hợp đồng và kiểm tra dữ liệu
    widgets/                Thành phần và bộ màu gốc
    assets/                 Font, icon Lucide, ảnh và giấy phép
  tests/                    API, phân quyền, phiên, định dạng
  scripts/                  Chuẩn bị asset và QA native tách biệt
```

Mạng chạy trên worker, thay đổi widget chạy trên Kivy Clock/main thread. Phản hồi cũ bị bỏ khi thế hệ yêu cầu thay đổi. Mỗi lần đăng xuất/xác thực mới xóa cache người dùng cũ.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest apps/backend/tests apps/mobile/tests -q
.\.venv\Scripts\python.exe -m apps.mobile.scripts.mobile_qa
.\.venv\Scripts\python.exe -m apps.mobile.scripts.clay_ui_qa
.\.venv\Scripts\python.exe -m apps.mobile.scripts.mobile_editing_qa
.\.venv\Scripts\python.exe -m apps.mobile.scripts.mobile_reviews_qa
.\.venv\Scripts\python.exe -m apps.mobile.scripts.mobile_collaboration_qa
```

`clay_ui_qa` kiểm tra riêng giao diện clay bằng HTTP fixture trong bộ nhớ, không dùng backend, PostgreSQL hay Supabase thật: 44 bố cục ở 320/390/420/768 px, đăng nhập sai/đúng, hiện mật khẩu, cấu hình máy chủ, tìm kiếm, bộ lọc, tab chi tiết, hộp thư, tài khoản, lỗi mạng và đăng xuất. Báo cáo: `test-results/mobile-clay/report.json`. Thêm `--screenshots` khi cần lưu ảnh kiểm tra; mặc định không lưu ảnh. Script `prepare_assets` cần FontTools và Playwright ở môi trường phát triển; app chạy bình thường không cần các công cụ này.

Native QA dùng cửa sổ ẩn, FastAPI thật và PostgreSQL tạm qua PGlite; chụp ảnh và kiểm tra pixel Kivy ở 320/390/420/768. Không kết nối Supabase thật. Cần thêm Playwright/Edge và bộ PGlite QA hiện có trong `.local/frontend-tools/node_modules`. Ảnh: `test-results/mobile-native-*.png`.

`mobile_editing_qa` kiểm tra riêng các luồng ghi bằng cửa sổ Kivy ẩn và API giả trong RAM: tạo/sửa chiến dịch, công việc/tiến độ, nội dung, kết quả, mất phản hồi/chống trùng, xung đột và hết phiên. Không cần PGlite hoặc Supabase; ảnh ở `test-results/mobile-editing/`. Kiểm thử pytest kiểm tra thêm hợp đồng với FastAPI/CSRF và các bộ kiểm tra dữ liệu thật của backend. Chưa nghiệm thu ghi dữ liệu trên Supabase thật hoặc thiết bị Android.

`mobile_reviews_qa` dùng cửa sổ Kivy ẩn → FastAPI thật → các RPC/SQL hiện có trên PGlite trong RAM. Kiểm tra chuyển cấp duyệt, yêu cầu sửa, ngân sách, từ chối/gửi lại/duyệt/xác nhận thanh toán, mất phản hồi và xác nhận lại sau xung đột. `test_reviewing_postgres.py` kiểm tra thêm rút hồ sơ/đề nghị và chặn đợt thanh toán cuối chưa đủ điều kiện. Cần Node và `npm.cmd install --prefix .local/frontend-tools --no-audit --no-fund @electric-sql/pglite` từ gốc dự án. Không kết nối hoặc đổi schema/dữ liệu Supabase thật; ảnh ở `test-results/mobile-reviews/`.

`mobile_collaboration_qa` dùng cùng PostgreSQL trong RAM để kiểm tra Kivy → FastAPI → RPC cho tìm/lọc/phân trang/hồ sơ KOC, shortlist, báo giá/chốt giá, hợp đồng gửi/ký, mất phản hồi, xung đột và quyền xem/sửa. Ảnh ở `test-results/mobile-collaboration/`. `test_collaboration_postgres.py` kiểm tra thêm đưa hợp đồng về bản nháp/hủy, ngăn xóa KOC có ràng buộc và giữ giá tham khảo toàn kho. Không dùng Supabase thật hoặc dữ liệu KOC thật trong kiểm thử.

Test khởi động Windows chạy trong process mới ở DPI 0/96/144/192 và các mức font scale, kiểm tra cỡ chữ dương, đúng tỉ lệ và texture thực tế. Theme khởi tạo cả density lẫn font scale trước khi đổi sang `sp`, tránh lỗi chữ thành nét chấm khi mở cửa sổ ở scale 150%.

Nguồn thư viện: [cài Kivy 2.3.1](https://kivy.org/doc/stable/gettingstarted/installation.html), [Clock/main thread](https://kivy.org/doc/stable/api-kivy.clock.html).

