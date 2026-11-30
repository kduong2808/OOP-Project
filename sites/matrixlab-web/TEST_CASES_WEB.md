# Rà soát test case MatrixLab Web

**Ngày chạy:** 26/11/2026. **Môi trường:** Chrome trên Windows, [MatrixLab Production](https://matrixlab-web.vercel.app/) và Python cục bộ với bridge trong `dist/python`.

Checklist dùng đúng [30 mã cấp lá](../../docs/deliverables/leaf_manifest.json). **Đạt** nghĩa là ca đã có bằng chứng cho các điều kiện của lá trong dữ liệu thử. **Đạt một phần** nghĩa là mới xác minh một số điều kiện hoặc cần thêm ca biên. **Chưa đạt** ghi phần mục tiêu còn thiếu qua đối chiếu mã hay giao diện. **Chưa chạy** nghĩa là chưa thực thi ca theo các bước ghi trong bảng.

## Bằng chứng

- **B1** — `python -B sites/matrixlab-web/test_web.py` đạt 15/15. Bộ test bao gồm kiểm tra cả 15 phép tính trả thành phần hữu hạn và xuất/đọc lại NPZ, kiểm tra round-trip CSV/MTX/NPZ, dữ liệu lỗi, dự án, lưu bản chụp, phân rã và giải hệ thưa. Tên test chi tiết ở [test_web.py](test_web.py).
- **B2** — Đối chiếu trực tiếp qua `bridge.dispatch` với NumPy, SciPy và công thức độc lập. Dung sai tuyệt đối và tương đối dùng (10^{-10}), trừ khi ghi khác. Kết quả cụ thể nằm tại các dòng tương ứng.
- **B3** — Trên Chrome/Vercel, giải hệ với B là cột không cho X bằng `[0, 0, 0]ᵀ` và phần dư chuẩn hóa `0.0000e+0`. LU trên mẫu A cho `Tái dựng PA = LU: 0.0000e+0`. Lịch sử ghi cả hai lượt và mở lại được LU.
- **B4** — Chrome/Vercel. Lịch sử trống có nền `rgb(255,255,255)` ở Light và `rgb(23,30,48)` ở Dark. Thanh bên Dark là `rgb(24,27,50)`. Phím mũi tên tăng chiều rộng từ 216 lên 232 px. Bộ chọn Mở dự án khai báo `.matrixlab,.json,.txt,.xlsx`. Hộp tài khoản hiện nút Google, ảnh linh vật tải được, nút dùng với tư cách khách đóng hộp.
- **B5** — Chrome/Vercel, phòng thí nghiệm, seed 42. Mẫu mặc định đạt dung sai ở bước 1 cho cả CG và SD. Benchmark trả 8 dòng với N = 16, 32, 64, 128 và bật nút CSV. Tại N = 128, CG dùng 16 bước, phần dư `7.413e-10`, SD dùng 27 bước, phần dư `7.989e-10`.
- **B6** — Chrome/Vercel, viewport 390 × 844. Chiều rộng nội dung đo được 375 px. Menu mở ở chế độ hộp thoại, nút đóng trả focus về nút mở và tay nắm đổi kích thước được ẩn.
- **Mã** — Đối chiếu triển khai hiện tại. [app.js](dist/app.js) · [computations.py](dist/python/computations.py) · [sparse_engine.py](dist/python/sparse_engine.py) · [solver.js](dist/lab/solver.js).

## Checklist theo cây phân rã

| Mã chức năng | Đầu vào hoặc thao tác | Kết quả mong đợi | Kết quả thực tế | Bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| F1.1 Tạo dự án | Tạo phiên rỗng có tên, lặp lại tên đã tồn tại | Phiên mới rỗng, giữ dự án cũ | Bàn tính khởi tạo mẫu A/B/S. Chưa thấy luồng tạo dự án rỗng có tên riêng | Mã | Chưa đạt |
| F1.2 Mở dự án | Phiên hợp lệ có A/B, lịch sử, tùy chọn và bản lỗi | Khôi phục toàn bộ, giữ phiên nếu tệp lỗi | Bridge đọc schema cũ và phiên phòng thí nghiệm, giữ bản nháp B, từ chối dữ liệu kết quả sai. Chưa chạy lại bộ chọn tệp trên trình duyệt | B1 | Đạt một phần |
| F1.3 Lưu dự án | Phiên chứa dữ liệu phức/thưa, mô phỏng lỗi ghi | Dữ liệu đủ sau khi mở lại, bản lưu trước an toàn | Bridge kiểm chứng round-trip dự án và dữ liệu ma trận. Chưa thử lỗi khi tải tệp hoặc ghi tự lưu | B1 | Đạt một phần |
| F1.4 Khôi phục phiên | Tải lại trang sau khi chỉnh B và có tự lưu | Hiện mốc lưu và hỏi trước khi phục hồi | Web có tự phục hồi localStorage. Luồng chọn hoặc xác nhận theo mốc thời gian còn thiếu | Mã | Chưa đạt |
| F2.1 Tạo ma trận | Tạo 3 × 2, chạy bộ sinh hai lần cùng seed | Kích thước đúng và sinh tái lập | Bàn tính có nhập kích thước và nút ngẫu nhiên. Seed nằm ở phòng thí nghiệm, chưa có cho bộ sinh của bàn tính | Mã | Chưa đạt |
| F2.2 Sửa dữ liệu | Ô có `NaN`, vùng dán sai số, vùng dán đúng | Báo đúng ô và giữ toàn bộ vùng trước khi sửa | Bridge từ chối dữ liệu không hợp lệ. Chưa chạy lại sửa ô và dán vùng ở trình duyệt | B1 | Đạt một phần |
| F2.3 Đổi tên và mô tả | Ma trận đang dùng làm B, tên mới trùng tên khác, mô tả | Tên duy nhất. Giữ liên kết bằng ID và cập nhật mô tả | Kho theo tên. Đổi tên có cập nhật lựa chọn B. Chưa thấy trường mô tả hoặc liên kết bằng ID | Mã | Chưa đạt |
| F2.4 Xóa ma trận | Xóa một ma trận dùng trong lịch sử đã chạy | Hỏi trước khi xóa. Snapshot còn nguyên | Bridge giữ snapshot riêng. Ca xác nhận xóa và mở lại lịch sử sau xóa chưa chạy trong lượt này | B1 | Đạt một phần |
| F2.5 Nhập tệp | CSV, MTX, NPZ thực/phức, COO rỗng và tệp sai | Đọc đúng giá trị, kích thước và kiểu, từ chối tệp sai | Round-trip dữ liệu qua bridge đạt. Cần thêm ca tệp sai và kiểm tra bộ chọn tệp trên bản web | B1 | Đạt một phần |
| F2.6 Xuất ma trận | Xuất rồi nhập lại CSV, MTX, NPZ với dữ liệu phức và thưa | Khớp kích thước, giá trị, tọa độ khác 0 | So sánh tự động kích thước và bộ tọa độ/giá trị khác 0 đều khớp | B1 | Đạt |
| F3.1 Cộng trừ nhân | A = [[1+2j, 2], [3, 4−j]], B = [[1, 0], [2, 4]], ca sai kích thước | Khớp NumPy. Từ chối cộng và nhân sai kích thước | Cả ba phép khớp. Hai ca sai kích thước bị từ chối | B2 | Đạt |
| F3.2 Chuyển vị và liên hợp | Cùng A phức F3.1, thực hiện mỗi phép hai lần | Khớp Aᵀ và Aᴴ. Sau hai lần trả lại A | Khớp cả bốn phép so sánh | B2 | Đạt |
| F3.3 Thống kê | Ma trận đặc vuông và ma trận chéo thưa | Kích thước, nnz, mật độ, chuẩn, hạng và chỉ số phù hợp backend | Kiểm tra được hạng cấu trúc thưa. Chưa đối chiếu đủ các trường thống kê đặc và thưa | B1, Mã | Đạt một phần |
| F3.4 Nghịch đảo và giả nghịch đảo | A phức khả nghịch, ma trận suy biến, chữ nhật, ma trận hạng 1 | Kết quả khớp SciPy và bốn đẳng thức Penrose. Từ chối nghịch đảo đầu vào sai | Khớp SciPy. Bốn sai số Penrose dưới 1e-10. Hai ca nghịch đảo sai bị từ chối | B2 | Đạt |
| F4.1 Phân rã LU | Mẫu A ở web, COO cần pivot, ma trận chữ nhật/thưa | Tái tạo với hoán vị đúng. Dùng đường thưa khi đầu vào lớn | Trên web tái dựng PA = LU có sai số 0. Bridge kiểm chứng từng quy ước pivot thưa và chặn đường chuyển đặc trong ca lớn | B1, B3 | Đạt |
| F4.2 Phân rã QR | A phức 3 × 2 và ca thưa phức/chữ nhật | Tái tạo, trực chuẩn, thỏa tiêu chí SPQR của hồ sơ | Đặc Householder và thưa Givens tái tạo/trực chuẩn đạt. Ca thưa có xuất chuỗi xoay. Backend SPQR còn thiếu theo hồ sơ | B1, B2, Mã | Chưa đạt |
| F4.3 SVD đầy đủ | A phức [[1+j, 2], [0, 3], [4, 2−j]] | Hai giá trị kỳ dị. Khớp SciPy và kiểm chứng hai cơ sở | Hai giá trị khớp SciPy, các sai số tái dựng, bộ ba và trực chuẩn đều dưới 1e-10 | B2 | Đạt |
| F4.4 SVD một phần | Ma trận đường chéo thưa lớn, k = 3 | Trả [7, 4, 3] theo thứ tự, phần dư nhỏ | Ba giá trị khớp, phần dư bộ ba dưới 1e-10. Ca vượt giới hạn toàn phổ bị từ chối | B1 | Đạt |
| F5.1 Toàn bộ trị riêng | A = [[0, −1], [1, 0]] | Trị riêng ±j và từng cặp thỏa Av = λv | Giữ hai giá trị phức và từng cặp thỏa đẳng thức trong dung sai | B2 | Đạt |
| F5.2 Một phần trị riêng | COO đường chéo lớn, k = 3, k hoặc kích thước sai | Trả [7, 4, 3], xử lý sai tham số và khi chưa hội tụ | Phổ mẫu và phần dư dưới 1e-10 đã đạt. Chưa tạo ca không hội tụ và kiểm tra thông báo trên UI | B1 | Đạt một phần |
| F6.1 Giải hệ đặc | A = [[0, 2], [3, 4]], B = A·X với hai cột phức. Hệ suy biến | Nghiệm đúng, báo suy biến, lưu phần dư và cảnh báo điều kiện số | Nghiệm khớp, hệ suy biến bị từ chối. Web hiển thị phần dư. Chưa thấy phép đo điều kiện số riêng cho lần giải thành công | B2, B3, Mã | Đạt một phần |
| F6.2 Giải hệ thưa | Hệ thưa lớn với hai vế phải trong test tích hợp | Nghiệm đúng, theo dõi trạng thái và giữ đường tính thưa | Kết quả khớp hai vế phải, test cấm gọi Matrix.dense. Giải trực tiếp bằng khử pivot đã kiểm tra. Cần kiểm thử giao diện về thông tin backend/trạng thái | B1 | Đạt một phần |
| F6.3 Bình phương tối thiểu | A = [[1, 2], [2, 4], [3, 6]], B = [1, 3, 4]ᵀ và ca phức thưa | Nghiệm khớp đối chiếu. Ghi phần dư và điều kiện tối ưu | Nghiệm đặc thiếu hạng khớp scipy.linalg.lstsq, điều kiện tối ưu 5.831e-17. Ca thưa LSMR phức khớp. Cần xác nhận mô tả loại nghiệm | B1, B2 | Đạt một phần |
| F7.1 Cấu trúc thưa và fill-in | A thưa có phần tử phát sinh sau LU | Hiện đúng các vị trí khác 0 và so sánh A với nhân tử theo hoán vị | Tab Cấu trúc vẽ theo ma trận đầu vào. Chưa thấy luồng so sánh A và các nhân tử đúng tiêu chí | Mã | Chưa đạt |
| F7.2 Phổ giá trị kỳ dị | Cùng ma trận chạy k = 0 và k = 3 | Đồ thị có trục, thứ tự và nhãn phổ đúng | Thành phần số trả được giá trị kỳ dị. Chưa thấy đồ thị phổ theo tiêu chí | B1, Mã | Chưa đạt |
| F7.3 Minh họa vector riêng | 2D thực phù hợp và mẫu 2D có trị riêng phức | Hình học chỉ hiện với ca thực phù hợp. Ca khác giải thích bằng số | Cặp trị riêng/vector được tính. Chưa thấy minh họa hình học 2D | B2, Mã | Chưa đạt |
| F7.4 Minh họa LU từng bước | A = [[0, 2], [3, 4]] | Thấy pivot, đổi hàng, khử và trạng thái từng bước | Bridge ghi đổi hàng 1 và 2 và pivot/khử cho hai cột. Chưa thấy bảng trạng thái từng bước | B2, Mã | Đạt một phần |
| F8.1 Xem lại phép tính | Tính giải hệ và LU, mở kết quả cũ, sửa A sau khi tạo snapshot | Mở đúng snapshot và giữ đầu vào cũ | Mở lại LU trên Vercel. Bridge xác nhận giữ snapshot độc lập với A hiện tại | B1, B3 | Đạt |
| F8.2 So sánh phương pháp | CG/SD cùng seed 42, dãy N = 16 đến 128 | Cùng hệ, có chạy làm nóng và lặp để lấy trung vị, phần dư thật | Có bảng đủ 8 dòng và phần dư thật. Mỗi phương pháp chạy một lần mỗi N, thiếu làm nóng và trung vị | B5, Mã | Chưa đạt |
| F8.3 Xuất báo cáo | Tính LU rồi tải HTML và CSV của cùng phiên | Tệp mở độc lập, đủ đầu vào, backend, số liệu và cảnh báo | Mã nút Báo cáo sinh HTML. Khi bấm trên Chrome, công cụ kiểm thử hết thời gian chờ sự kiện tải nên chưa xác nhận tệp. CSV hiện có cho thành phần/benchmark, còn thiếu CSV tổng hợp theo hồ sơ | Mã, thao tác Chrome | Chưa đạt |

## Ca hồi quy bổ sung của bản web

| Mã chức năng | Đầu vào hoặc thao tác | Kết quả mong đợi | Kết quả thực tế | Bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| WEB-UI-01 Giao diện và đổi độ rộng | Lịch sử trống, chuyển Light/Dark, dùng phím phải trên tay nắm | Nền phù hợp theme, độ rộng tăng | Nền và chiều rộng thay đổi theo thiết kế | B4 | Đạt |
| WEB-UI-02 Giao diện điện thoại | Khung 390 px, mở/đóng điều hướng và kiểm tra trả focus | Không tràn trang, thanh bên hoạt động đúng | Nội dung rộng 375 px. Menu mở/đóng được và trả focus về nút mở | B6 | Đạt |
| WEB-IO-01 Mở TXT/XLSX | TXT `2 1 / 0 3` theo hai dòng. Excel có các sheet A/B. Thử thêm tệp hỏng | A/B nạp đúng và tệp hỏng giữ nguyên phiên | Bộ chọn công khai có hai phần mở rộng. Bộ đọc mẫu đã được thử riêng ở lượt trước. Chưa có ca Vercel trọn luồng | B4, [bộ đọc Excel](dist/workbook-import.js) | Đạt một phần |
| WEB-AUTH-01 Hộp tài khoản | Bấm nút tài khoản và chọn dùng với tư cách khách | Thấy nút Google, linh vật và có thể quay lại bàn tính | Nút Google hiện, ảnh tải được, đóng hộp thành công | B4 | Đạt |
| WEB-AUTH-02 Đồng bộ tài khoản | Hai tài khoản test, lưu dữ liệu mẫu trên một thiết bị, mở lại từ thiết bị khác | Mở được đúng snapshot của mình. Tài khoản khác giữ kho riêng | Chưa có phiên đăng nhập test để xác nhận lưu, nạp hoặc cách ly tài khoản | Ca dự kiến | Chưa chạy |
| WEB-ALG-01 Cholesky | A Hermitian xác định dương [[4, 1−j], [1+j, 3]] và A bất định [[1, 2], [2, 1]] | LLᴴ khớp A, từ chối trường hợp bất định | Cả hai điều kiện đạt ở bridge | B2 | Đạt |

## Rà soát lại

1. Kiểm tra trọn luồng chọn tệp TXT/XLSX, tệp lỗi và khôi phục dự án ở Vercel, rồi so sánh nội dung A/B và lịch sử trước/sau.
2. Dùng hai tài khoản test riêng để kiểm tra đăng nhập, bản lưu, mở lại sau đăng xuất và cách ly dữ liệu. Dùng bản lưu mẫu để tránh thay dữ liệu đang sử dụng.
3. Đóng từng khoảng trống theo hồ sơ, nhất là F4.2, F7.1–F7.4, F8.2 và F8.3. Mỗi tiêu chí thiếu cần một ca có kết quả thực tế trước khi đổi trạng thái.
4. Cập nhật README và hướng dẫn trong web. README hiện vừa mô tả tài khoản Supabase, vừa ghi rằng hệ thống không có máy chủ lưu tài khoản/dự án. Hướng dẫn Mở dự án cần nêu thêm TXT và XLSX.
