# Rà soát MatrixLab — 19/11/2026

## Nguồn và phạm vi

Đọc ba tệp Python và README trong `C:/Users/admin/Downloads/MatrixLab.zip`. ZIP gốc giữ nguyên. Bản desktop đã rà soát nằm ở `reviewed/MatrixLab`; website nằm trong thư mục này. Yêu cầu tạo website và phong cách “đẹp, ngộ nghĩnh chút” là hướng thực hiện mới nhất.

## Phát hiện và xử lý

| Phát hiện trong bản ZIP | Tác động | Xử lý |
| --- | --- | --- |
| `np.linalg.norm` bình phương trực tiếp có thể tràn ở cỡ 1e200 hoặc triệt tiêu ở 1e-200 | Có thể nhận chỉ số không hữu hạn hoặc hiểu nhầm độ chính xác | Dùng chuẩn có chia tỉ lệ; chặn overflow/invalid, kiểm tra chỉ số hữu hạn; thêm hồi quy hai miền số |
| Hàm LU công khai sao chép nguyên dtype đầu vào | Gọi LU trực tiếp với mảng int có thể cắt phần thập phân hoặc lỗi phép trừ | Chuẩn hóa float/complex trước khử pivot |
| Tham số k được kiểm tra sau SVD | Tính toàn bộ dù k sai; lỗi điều kiện khó hiểu | Kiểm tra k, kích thước và B trước tính; web hiển thị hướng dẫn tương ứng |
| Kiểm tra dữ liệu phiên trong dự án chưa đủ | Dự án có result/verify sai kiểu, B hỏng, tên trùng, ms NaN có thể được nhận rồi làm hỏng UI | Kiểm tra trước khi thay phiên; bổ sung kiểu, hữu hạn, tên/ID trùng; kiểm tra metrics/previews/plot của web |
| Nghiệp vụ tính toán và giao diện cùng tệp | Khó kiểm tra và dùng lại | Tách computations, project_store, theme; web dùng JSON bridge và worker |
| Tham số hiện đồng loạt; thông báo lỗi xa trường | Người dùng khó biết điều kiện và sửa ô nào | Hiện B/k theo phép tính, nhãn rõ, đánh dấu ô và focus vào lỗi |
| Bộ smoke có ca đúng nhưng ít trường hợp biên/đối chiếu độc lập | Chưa đủ kết luận thuật toán | Thêm LU chữ nhật, phức, thiếu hạng; SVD cắt hạng; Penrose; nhiều RHS; SciPy làm oracle độc lập |
| Dữ liệu thưa vẫn chuyển đặc, k chỉ cắt phổ sau tính | Khác backend sparse thật trong baseline | Công bố rõ trong UI/README. Chưa nghiệm thu sparse LU/QR/SVD/eigen |

Không thấy bằng chứng phải thay thuật toán LU hiện tại ở các miền đã kiểm tra: xác nhận P·A = L·U cho hơn 200 ma trận cố định/ngẫu nhiên, gồm chữ nhật, phức và thiếu hạng. Điều này không chứng minh mọi kích thước và độ điều kiện đều ổn định.

## Bằng chứng tự động

- Bản ZIP ban đầu: `smoke.py` qua ba nhóm, gồm 15 phép tính và các luồng desktop.
- Sau sửa: `test_review.py` có 24 test qua; gồm SciPy đối chiếu SVD/bình phương tối thiểu. Smoke cũ chạy lại qua.
- Website: `test_web.py` có 6 nhóm test qua; toàn bộ 15 phép tính trả thành phần hữu hạn, xuất rồi nhập NPZ khớp giá trị. CSV/MTX/NPZ giữ dữ liệu thực/phức, COO rỗng/lớn.
- JavaScript app/worker qua kiểm tra cú pháp Node.

## Kiểm tra trình duyệt

- NumPy 2.4.6 tải thành công qua Pyodide 314.0.8 trong Web Worker.
- 15 phép tính được chạy trực tiếp qua nút website, cả 15 trả trạng thái Hoàn tất với dữ liệu mẫu hợp lệ.
- LU: phần kiểm chứng hiển thị sai số tái dựng 0 trên dữ liệu mẫu; không dùng số giả cho thời gian.
- Bố cục desktop 1440 px và mobile 390 px đã xem trực tiếp. Mobile không tràn chiều ngang toàn trang; bảng ma trận được cuộn trong vùng riêng khi cần.
- Các luồng kiểm thử bổ sung được cập nhật sau khi thực hiện; không mặc nhiên tính là đạt chỉ vì có nút.
- Tải dự án `.matrixlab` bằng nút Lưu; đọc được schema 1, 3 ma trận và 16 snapshot. Mở lại qua bộ chọn tệp và hộp thoại xác nhận thành công.
- Lưu thành phần vào kho, đổi tên bằng textbox một dòng và hiển thị tên mới thành công.
- Nhập `nan` vào ô (1,1): lỗi xuất hiện đúng vị trí. Sửa lại `4` và chạy LU thành công.
- Hủy SVD trên COO kích thước 800 × 500 (5.000 dòng tọa độ): worker kết thúc, lịch sử ghi Đã hủy, UI vẫn thao tác được và bộ tính khởi động lại.
- Xuất A qua nút MTX: đọc lại tệp tải về bằng parser Python, xác nhận kích thước 3 × 3, nnz = 7 và toàn bộ giá trị đúng.

## Triển khai

Website được triển khai production lên **https://matrixlab-web.vercel.app/** trong project `phuong-aaca/matrixlab-web`. CLI xác nhận phạm vi tài khoản có plan `hobby`; không nâng cấp gói hoặc mua tên miền. Kiểm tra HTTP không dùng phiên đăng nhập nhận 200, nội dung MatrixLab và không có trang đăng nhập Vercel. Bạn bè có thể truy cập URL production công khai. Deployment ID: `dpl_4i7jJJ4s6iGxdceexzxra1ffSz8a`.

Kiểm tra trực tiếp trên URL production: NumPy 2.4.6 tải thành công, chạy LU mẫu thành công, tab Kiểm chứng hiển thị sai số tái dựng `0.0000e+0`. Đây là kết quả tính thực tế của mẫu, không phải tuyên bố sai số bằng 0 cho mọi đầu vào.

Chính sách chi phí tham khảo ngày 19/11/2026: [Vercel Hobby](https://vercel.com/docs/plans/hobby) miễn phí cho dự án cá nhân phi thương mại trong hạn mức. Không cam kết vô hạn dung lượng/lưu lượng hoặc miễn phí mọi tính năng khác.

## So với baseline 8 nhóm / 30 lá

Website đã bổ sung backend thưa trong trình duyệt. QR dùng Givens. Yêu cầu SuiteSparse SPQR trong baseline vẫn chưa được nghiệm thu. Các mục còn lại cần kiểm tra gồm benchmark so sánh phương pháp, trực quan phổ SVD và hình học vector riêng, minh họa fill-in sau phân rã, xuất báo cáo CSV và khôi phục dự án kiểu backup/version.

## Cập nhật backend thưa và nhập B

- Đã chạy 12 kiểm thử tích hợp. Bộ kiểm thử có tình huống cấm gọi `Matrix.dense()` khi tính LU, Cholesky, giải hệ, SVD và trị riêng trên ma trận thưa vượt giới hạn cũ. Kết quả thưa vẫn xuất và nhập được qua NPZ.
- Đã chạy LU, QR, Cholesky, SVD và trị riêng trên trình duyệt với ma trận đường chéo 1.200 × 1.200. SVD và trị riêng với `k = 3` trả đúng 7, 4 và 3. Đã kiểm tra QR phức chữ nhật bằng tích Q·R và Qᴴ·Q. Với QR có nhiều fill-in, hệ thống có thể xuất Q dưới dạng chuỗi xoay và R dạng COO.
- Đã nhập B bằng ô, chuyển sang văn bản và về ô mà vẫn giữ giá trị. Đã giải hệ từ B sửa trực tiếp và từ B dạng COO. Bản nháp B được khôi phục qua tự lưu. Khi đổi phép toán, công thức trạng thái chờ đổi theo và kết quả phép trước được giữ trong lịch sử.
- SVD và trị riêng toàn phổ vẫn giới hạn theo chế độ đặc. Các giới hạn riêng và phương pháp tính được nêu trong README và hiển thị theo từng phiên.
- Giải hệ ba đường chéo 10.000 × 10.000 trên Python cục bộ với 29.998 phần tử khác 0 trả nghiệm toàn số 1. Phần dư chuẩn hóa là 2,99 × 10⁻²⁰. Ba mảng CSR của đầu vào chiếm 399.980 byte, so với 800.000.000 byte nếu lưu toàn bộ đầu vào bằng float64 đặc. Các con số này chỉ so sánh nơi lưu ma trận đầu vào.
- Đã cập nhật Vercel tại URL production đang dùng. HTML, JavaScript, worker và module thưa trên URL công khai trả HTTP 200 và khớp nội dung cục bộ. Website tải được NumPy và hai trình soạn A/B trong trình duyệt. Bản triển khai: `dpl_5NeggtrbysquuY7vabVT2faRZhiP`.
