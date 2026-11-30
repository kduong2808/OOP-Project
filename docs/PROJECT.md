# Hồ sơ phát triển theo năm bước

## 1. Khảo sát

Đối tượng: sinh viên học đại số tuyến tính và giảng viên xem demo. Nhu cầu giả định: nhập dữ liệu không cần viết mã, tính phân rã, xử lý ma trận thưa, kiểm chứng kết quả. Chưa có phỏng vấn người dùng; đây là khảo sát tài liệu và yêu cầu đề bài.

Chọn Python, SciPy, NumPy và Qt để tách trách nhiệm thiết kế ứng dụng khỏi thuật toán số đã được thư viện cung cấp. Ứng dụng chạy cục bộ, không cần máy chủ hoặc tài khoản.

## 2. Phân tích

Tác nhân chính: người sử dụng. Các ca sử dụng: nhập/tạo A và B; chọn phép toán; tính và xem kết quả; trực quan; xuất dữ liệu; lưu/mở phiên; xem lịch sử.

Điều kiện: dữ liệu hữu hạn, hàng có độ dài bằng nhau; phép cộng/trừ cùng kích thước; nhân tương thích; trị riêng và giải trực tiếp yêu cầu A vuông; vế phải cùng số hàng A. Kết quả hỗ trợ số phức. Hệ suy biến báo lỗi hoặc dùng bình phương tối thiểu có chủ đích.

Phi chức năng: giao diện tiếng Việt, không khóa cửa sổ khi tính, giới hạn chuyển dạng đặc để tránh cấp phát lớn, giữ độ chính xác khi xuất dữ liệu.

## 3. Thiết kế

Phụ thuộc: giao diện → đối tượng phép toán → mô hình ma trận và SciPy. Dịch vụ lưu trữ độc lập với giao diện. Worker chụp đầu vào trước khi chạy; kết quả trả về bằng signal của Qt.

Kế thừa: Matrix → DenseMatrix/SparseMatrix; MatrixOperation → DecompositionOperation/EigenOperation/SolveOperation/BasicOperation. Đóng gói: ma trận đặc chỉ đọc; dữ liệu thưa trả bản sao. Đa hình: mọi phép toán có execute(a,b,k). Kết hợp: cửa sổ chứa editor, bảng và worker.

## 4. Cài đặt

Điểm vào run.py. Chức năng, cấu trúc tệp và lệnh cài được mô tả trong README. Ngẫu nhiên dùng seed cố định cho demo tái lập. Tệp phiên ghi qua tệp tạm và thay thế sau khi ghi thành công.

## 5. Kiểm thử

Kiểm tra đẳng thức phân rã, tính trực chuẩn, phần dư hệ và trị riêng; trường hợp ma trận chữ nhật, phức, suy biến, ma trận 0; nhập sai; vòng đọc/ghi CSV, MTX, NPZ và phiên. Không so sánh trực tiếp các vector riêng/phân rã vì dấu hoặc cơ sở có thể khác nhưng vẫn đúng.

Kịch bản demo: mở mẫu → giải hệ (nghiệm toàn 1) → LU/QR/SVD và sai số → nhập ma trận quay [[0,-1],[1,0]] để xem trị riêng ±j → tạo CSR → trực quan → giải hệ thưa với vế phải tương thích → lưu và mở phiên → nhập sai để trình bày xử lý lỗi.
