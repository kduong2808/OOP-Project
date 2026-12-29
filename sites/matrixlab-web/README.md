# MatrixLab Web

Website công khai: **https://matrixlab-web.vercel.app/** — triển khai bằng Vercel Hobby, bạn bè không cần tài khoản Vercel để sử dụng.

Website tiếng Việt để thực hành đại số tuyến tính, chuyển từ mã Tkinter trong `MatrixLab.zip` sang giao diện web. Hướng thiết kế: nền sáng, chữ Nunito Sans, ô số monospace, tím – vàng – xanh mint, linh vật ma trận và trạng thái rỗng có hướng dẫn. Tham khảo UI/UX Pro Max, Google Stitch và mẫu giáo dục vui nhộn trên Canva; không dùng mẫu Canva làm mã ứng dụng.

## Chạy tại máy

Tại thư mục này:

```powershell
python -m http.server 8766 --bind 127.0.0.1 --directory dist
```

Mở `http://127.0.0.1:8766/`. Cần Internet để tải Pyodide 314.0.8 và NumPy vào Web Worker ở lần tải đầu. Không mở trực tiếp bằng `file://`. Không cần cài NumPy hoặc Python cho người dùng website đã được triển khai; lệnh Python trên chỉ phục vụ máy chủ xem trước.

## Triển khai Vercel

Người dùng chọn Vercel và cho phép bạn bè truy cập qua liên kết công khai. `vercel.json` cấu hình website tĩnh, thư mục phát hành `dist`, không cần build hoặc server Python trên Vercel. Dùng tài khoản Hobby cho đồ án cá nhân phi thương mại và tên miền `vercel.app`; không tự nâng cấp gói hoặc mua tên miền. Gói miễn phí có giới hạn sử dụng theo chính sách Vercel.

```powershell
npx vercel login
npx vercel --prod
```

Chạy từ thư mục `matrixlab-web`, chọn tài khoản/phạm vi Hobby. Đăng nhập chỉ làm khi CLI chưa có phiên hợp lệ.

### Bật tài khoản Google

Web dùng Supabase Auth cho Google OAuth và lưu một bản dự án riêng cho mỗi người. Người dùng chọn **Lưu lên tài khoản** để đồng bộ kho, lịch sử và bản nháp A/B. Chọn **Mở bản lưu** trên thiết bị khác để nạp phiên đó. Lưu trữ cục bộ vẫn hoạt động cho khách.

1. Tạo dự án Supabase Free và chạy `supabase/account.sql` trong SQL Editor. Bảng `matrixlab_workspaces` dùng RLS để chỉ tài khoản sở hữu có quyền đọc và ghi. Nếu Data API của dự án chọn bật từng bảng, cấp quyền truy cập bảng này.
2. Tạo OAuth Client dạng Web trong Google Auth Platform. Thêm `https://matrixlab-web.vercel.app` làm JavaScript origin và thêm callback của Supabase (`https://<project-ref>.supabase.co/auth/v1/callback`) vào Authorized redirect URIs. Cấu hình client ID và client secret trong Google provider của Supabase. Chọn danh sách người dùng thử trong Google Auth Platform nếu consent screen ở chế độ Testing.
3. Trong cấu hình URL của Supabase Auth, dùng `https://matrixlab-web.vercel.app/` cho Site URL và Redirect URLs.
4. Trong Vercel Production, cấu hình `MATRIXLAB_SUPABASE_URL` và `MATRIXLAB_SUPABASE_PUBLISHABLE_KEY` (tiền tố `sb_publishable_`), rồi triển khai lại. Google client secret chỉ đặt trong Supabase. API công khai chỉ phát URL và publishable key khi cấu hình hợp lệ.

Kiểm tra với hai tài khoản khác nhau. Tài khoản thứ hai bắt đầu với kho đám mây rỗng. Mỗi tài khoản phải đăng nhập, lưu, mở lại bản lưu trên trình duyệt khác và đăng xuất được. Bản lưu mây nhận đến 2 MiB dữ liệu JSON trên giao diện. **Lịch sử → Sao lưu phiên** tải tệp đầy đủ trực tiếp từ thiết bị.

## Chức năng hiện có

- 22 phép tính, gồm RREF của A trong nhóm **Phép toán cơ bản** và **Giải hệ bằng RREF** trong nhóm **Giải hệ**. Giải hệ Gauss–Jordan phân loại theo từng cột B và trả nghiệm riêng cùng cơ sở nghiệm thuần nhất khi cần.
- **Công cụ học tập** gồm biến đổi sơ cấp trên hàng, phân tích tính chất, tìm cơ sở các không gian vector và đồ thị biến đổi 2D. Đồ thị cho phép thử trực tiếp các phần tử A và B. Phép tính trong lịch sử lưu đầu vào và kết quả lúc bấm tính.
- **Đọc ma trận từ ảnh**: `matrix-layout.js` làm sạch, xoay thẳng ảnh, bỏ khung và ngoặc rồi tách từng ô; `image-import.js` nhận dạng chữ số bằng Tesseract.js (tải từ CDN). Chữ số chưa chắc hiện dấu `?` để người dùng điền. Đọc số phức và chữ viết tay còn kém.
- **Thuật toán của bạn**: viết lớp Python kế thừa `LinearSolver` ngay trên trang, chạy cùng LU, QR, CG, SD trên một hệ. Khung so sánh tự tính phần dư từ A, B gốc. Mã chạy trong Web Worker của trình duyệt người dùng, không gửi lên máy chủ; nút Hủy dừng được vòng lặp vô hạn. Đây không phải hộp cát bảo mật, chỉ chạy mã bạn hiểu. Mã mẫu ở `dist/python/samples/`.
- **So sánh LU / QR / CG / SD** đo phần dư, thời gian của mỗi phương pháp và số vòng lặp lớn nhất trong các cột B. CG/SD cần A Hermitian xác định dương, dung sai phần dư cho từng cột là 10⁻¹⁰ và tối đa 1.000 vòng. Các công cụ mới nhận ma trận đặc tối đa 128 × 128. Đồ thị yêu cầu A thực 2 × 2 và B thực 2 × 1.
- **Xem từng bước** minh họa LU, QR, Cholesky, giải hệ bằng LU, Gauss–Jordan và biến đổi sơ cấp trên ma trận đặc. Có nút lùi, tiến và chạy tự động. Phần minh họa giới hạn 12 × 12. Với giải hệ bằng RREF, kích thước này tính trên ma trận ghép.
- Trong bảng ô A và B, **Enter** sang ô kế tiếp theo hàng và **Shift+Enter** về ô trước. **Ctrl+Enter** chạy phép tính.
- **Dùng làm A** và **Dùng làm B** nạp trực tiếp thành phần kết quả vào ô nhập với độ chính xác đầy đủ.
- Số thực/phức. A và B đều nhập bằng bảng ô hoặc văn bản/COO, có thể nhập tệp, lấy từ kho, chỉnh sửa và xuất riêng. Dự án tự lưu cả hai bản nháp.
- Kho ma trận: lưu/cập nhật, đổi tên, xóa, dùng lại làm A hoặc B.
- CSV, Matrix Market coordinate và NPZ dense/COO; xuất đầu vào và từng thành phần đầy đủ.
- Lịch sử chụp riêng đầu vào; kết quả, kiểm chứng, giải thích, cấu trúc khác 0; báo cáo HTML.
- **Tải kết quả** xuất thành phần CSV, báo cáo HTML hoặc lời giải LaTeX (.tex). Dùng XeLaTeX để biên dịch tệp .tex thành PDF.
- **Lịch sử → Sao lưu phiên** tải toàn bộ phiên dưới dạng JSON. **Mở dự án** nhận bản sao JSON và tệp `.matrixlab` cũ, cùng dữ liệu ma trận TXT/XLSX. Phiên cũng được tự lưu trên trình duyệt.
- Web Worker giữ giao diện phản hồi; Hủy/Esc kết thúc worker và khởi động lại bộ tính.
- Giao diện đáp ứng, nhãn nhập liệu, Tab và phím điều hướng tab, lỗi có vị trí ô, focus rõ, reduced motion và menu mobile có quản lý focus.

## Giới hạn phải hiểu đúng

Lõi từ `OOP PROJECT.zip` ngày 26/11/2026. Ma trận đặc dùng LU pivot hàng, QR Householder, SVD Jacobi một phía và Cholesky tự cài. Giải hệ đặc tái sử dụng nhân tử LU. Trị riêng đặc dùng NumPy.

COO được chuyển sang CSR hoặc CSC trong Web Worker. LU thưa và giải hệ thưa dùng khử pivot hàng tự cài. QR thưa dùng Givens và có thể xuất Q dưới dạng chuỗi xoay. Cholesky thưa dùng SuperLU, bình phương tối thiểu thưa dùng LSMR và phổ thưa dùng SciPy. Kết quả thưa được lưu và xuất ở dạng COO.

Đầu vào thưa có giới hạn 50.000 hàng/cột và 400.000 phần tử khác 0. Kích thước bộ cơ sở lặp, kết quả, bước khử và fill-in có giới hạn riêng. Giải hệ có thể cần lưu vế phải và nghiệm dạng đặc đã giới hạn kích thước. Thống kê thưa ghi hạng cấu trúc, là cận trên của hạng số. Chế độ `k = 0`, một số trường hợp `k` sát toàn phổ và phép nghịch đảo đầy đủ dùng backend đặc khi vừa giới hạn 900 hàng/cột và 400.000 ô. Báo cáo của từng phiên ghi backend thực tế. Thời gian đo không gồm tải thư viện, đọc tệp hay truyền dữ liệu từ worker.

**Thí nghiệm CG / SD** có sáu bộ dữ liệu, seed, điều khiển từng bước, hai đồ thị và bảng benchmark bốn cỡ N. Nút **Nạp cấu hình** đọc lại tệp JSON đã xuất; tệp sai bị từ chối và thí nghiệm đang mở giữ nguyên. Dùng **Xuất phiên A và B**, sau đó chọn **Mở dự án** trong Bàn tính để giải lại cùng hệ bằng LU. Trang thí nghiệm có thể xuất một gói chứa cấu hình, nghiệm, phần dư, đồ thị và bảng benchmark nếu đã đo.

Tự lưu dùng localStorage, phụ thuộc trình duyệt và dung lượng. Người dùng đăng nhập có thể chủ động lưu một bản lên tài khoản, hoặc tải JSON để giữ bản sao. Số phức dùng `1+2j` hoặc `1+2i`; ô trống trong bảng được hiểu là 0. Nhập ma trận tối đa 10 MB, dự án tối đa 30 MB (dung lượng tệp trước giải nén).

## Cấu trúc và quy ước

```text
matrixlab-web/
  dist/
    index.html              # Ngữ nghĩa và bố cục
    styles.css              # Tokens, thành phần, breakpoint, focus
    app.js                  # Trạng thái giao diện và tương tác
    editor.js               # Trình soạn ma trận dùng chung cho A và B
    worker.js               # Vòng đời các thư viện Python và thông điệp có ID
    favicon.svg
    python/
      matrix_files.py       # Mô hình Matrix bất biến; parser và I/O
      computations.py       # Kiểm tra điều kiện, thuật toán, chỉ số sai số
      sparse_engine.py      # Thuật toán CSR/CSC, giới hạn và kiểm chứng
      project_store.py      # Kiểm tra toàn bộ dự án trước khi thay phiên
      bridge.py             # Giao tiếp JSON, import/export, dữ liệu trực quan, bản ghi lỗi
      errors.py             # Bảng mã lỗi chung và các lớp ngoại lệ
      solver_contract.py    # Hợp đồng LinearSolver, LinearProblem, SolverComparison
      direct_solvers.py     # LUSolver, QRSolver
      iterative_solvers.py  # ConjugateGradientSolver, SteepestDescentSolver
      extra_tools.py        # Công cụ học tập; nơi lắp ráp bốn bộ giải để so sánh
    lab/
      experiment.js         # ExperimentConfig, Experiment (Factory Method)
      heat-experiment.js    # HeatExperiment cho bản đồ nhiệt
  test_web.py               # Kiểm thử đúng bridge phát hành
  test_units.py             # Từng lớp của Bàn tính, ca U
  test_cases.py             # Ca chuẩn K, ca lỗi L trên web và desktop
  test_custom.py            # Bộ giải do người dùng viết, ca T
  test_contract.py          # Hợp đồng bộ giải, hợp đồng lỗi, phép thử thưa
  test_lab.mjs              # Phòng thí nghiệm CG/SD
```

Tên Python dùng snake_case, lớp PascalCase; JavaScript dùng camelCase; ID/CSS dùng kebab-case; nhãn tiếng Việt độc lập tên mã. Màu dùng CSS semantic tokens. Python không phụ thuộc DOM; trình duyệt không tự viết lại các thuật toán NumPy. Khi sửa lõi, cập nhật và kiểm tra bản trong `dist/python`, tránh để hai bản desktop/web khác logic ngoài ý muốn.

## Kiểm thử

```powershell
python -B test_web.py
python -B test_units.py
python -B test_cases.py
python -B test_contract.py
python -B test_custom.py
node --test test_lab.mjs
node test_editor.mjs
```

Thêm phương pháp giải mới: viết lớp con của `LinearSolver`, rồi thêm đối tượng vào `COMPARISON` trong `extra_tools.py`.

Kiểm thử này chạy ở Python cục bộ có NumPy và SciPy. Bộ kiểm tra bao phủ 15 phép tính, kết quả thưa trên ma trận vượt giới hạn đặc, lưu nháp B và mở dự án cũ, xuất thành phần, ba định dạng tệp, đầu vào lỗi và dự án hỏng.

Nguồn tham khảo:
- [Google Stitch](https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-ai-ui-design/)
- [Canva: Yellow Red Playful Illustration Class Syllabus Education](https://www.canva.com/d/H0_u6CRikZBdPSd)
- [Pyodide Web Worker](https://pyodide.org/en/stable/usage/webworker.html)
- [NumPy Linear Algebra](https://numpy.org/doc/stable/reference/routines.linalg.html)
