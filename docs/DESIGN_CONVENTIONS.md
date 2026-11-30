# Yêu cầu và quy ước thiết kế MatrixLab

## Yêu cầu người dùng đã xác nhận

- Thiết kế là trọng tâm. Hoàn thiện khảo sát, phân tích và thiết kế trước khi tiếp tục triển khai. Mã ứng dụng hiện có được giữ nguyên cho đến khi người dùng yêu cầu tiếp tục.
- Mục tiêu là ứng dụng hoàn chỉnh, chất lượng tốt; không giới hạn phạm vi theo 7 ngày.
- Thiết kế theo quy ước thống nhất: style, font chữ, chuẩn đặt tên, kiến trúc project, Coding convention và Solution convention.
- Lựa chọn textbox, combo box và các thành phần nhập liệu theo kiểu dữ liệu và nghiệp vụ. Không lựa chọn chỉ theo hình thức hoặc tiện lập trình.
- Hồ sơ thiết kế cần chú trọng cây phân cấp chức năng, thực thể và quan hệ, sơ đồ lớp OOP, form Master–Detail và form nghiệp vụ. Phân biệt mô hình dữ liệu với mô hình lớp.

## Nội dung phải đặc tả trước khi cài đặt tiếp

1. UI/style convention: màu sắc, typography hỗ trợ tiếng Việt, phân cấp chữ, khoảng cách, căn lề, kích thước điều khiển, trạng thái tương tác và thông báo lỗi. Giá trị cụ thể chưa chốt.
2. Form/control convention: nhãn, tên điều khiển, kiểu dữ liệu, nguồn dữ liệu, mặc định, ràng buộc, trạng thái bật/tắt/chỉ đọc, sự kiện, thứ tự Tab và phím tắt. Textbox cho văn bản; lựa chọn có sẵn dùng combo box hoặc radio phù hợp; dữ liệu ma trận dùng bảng chỉnh sửa; tham số số có kiểm tra miền giá trị.
3. Naming convention: quy tắc thống nhất cho project, package, module, lớp, interface/lớp trừu tượng, hàm, biến, hằng, control, tệp dữ liệu và bài kiểm thử. Phân biệt tên mã nguồn với nhãn tiếng Việt trên giao diện.
4. Coding convention: định dạng mã, import, type hint, docstring, xử lý ngoại lệ, logging, kiểm tra đầu vào, quản lý tài nguyên, kiểm thử và công cụ kiểm tra tự động.
5. Solution convention: cấu trúc thư mục, trách nhiệm từng tầng/module, hướng phụ thuộc, điểm vào ứng dụng, cấu hình, tài nguyên, quản lý phiên bản phụ thuộc, môi trường, build/đóng gói, tài liệu và tổ chức test.
6. Kiến trúc: tách giao diện, điều phối nghiệp vụ, mô hình miền, backend tính toán và lưu trữ; đặc tả tác vụ nền và truyền kết quả. Không đặt toàn bộ nghiệp vụ trong xử lý nút bấm.

## Trạng thái

Baseline thiết kế 1.0 đã được lập theo yêu cầu chốt hồ sơ ngày 17/11/2026 tại docs/deliverables/MatrixLab_Ho_so_khao_sat_phan_tich_thiet_ke.docx. Các mục phía trên là danh mục yêu cầu gốc; giá trị cụ thể về UI, đặt tên, kiến trúc và kiểm thử được đặc tả trong hồ sơ Word. Khi có khác biệt về trạng thái chốt, đối chiếu GOAL.md và baseline mới nhất. Việc chốt hồ sơ không cho phép tự động tiếp tục cài đặt ứng dụng.
