# MatrixLab — Linear Algebra Studio

Ứng dụng desktop Python cho môn Lập trình hướng đối tượng. Dữ liệu được xử lý cục bộ.

## Khởi chạy

Yêu cầu Python 3.11 trở lên. Từ thư mục dự án:

```powershell
python -m pip install -r requirements.txt
python run.py
```

Trên Windows có thể mở `start.bat` sau khi cài thư viện.

## Chức năng

- LU (A = PLU), QR rút gọn, SVD rút gọn và phổ giá trị kỳ dị.
- Trị riêng/vector riêng phức; ma trận thưa trả một phần trị riêng môđun lớn nhất.
- Giải hệ trực tiếp và bình phương tối thiểu, nhiều vế phải.
- Cộng, trừ, nhân, chuyển vị, nghịch đảo, giả nghịch đảo, hạng, định thức, số điều kiện.
- Ma trận đặc và CSR; nhập/xuất CSV, Matrix Market, NPZ.
- Trực quan độ lớn phần tử và cấu trúc ma trận thưa.
- Lưu/mở phiên A, B và phép toán; lịch sử 20 kết quả trong phiên chạy.
- Luồng tính toán nền, kiểm tra đầu vào và sai số tái tạo/phần dư.

Nhập mỗi hàng trên một dòng; số cách nhau bằng khoảng trắng hoặc dấu phẩy. Dùng dấu chấm thập phân và `j` cho số phức. Mặc định A và B có nghiệm hệ X = [1,1,1]ᵀ.

## Giới hạn có chủ đích

- LU/QR/SVD, nghịch đảo và thống kê dùng bộ giải đặc; chuyển từ CSR cần xác nhận. Không chuyển ma trận trên một triệu ô sang dạng đặc.
- Bảng kết quả hiển thị tối đa 500 hàng × 100 cột; xuất tệp giữ toàn bộ kết quả.
- Nhập văn bản chỉnh sửa trực tiếp tối đa 2500 ô cho dữ liệu nạp/tạo; ma trận lớn nạp từ tệp hoặc dùng bộ tạo.
- Không hủy cưỡng bức tác vụ tính toán đang chạy; đợi hoàn tất trước khi đóng ứng dụng.
- Lịch sử kết quả chỉ tồn tại trong bộ nhớ. Tệp phiên lưu đầu vào, không lưu lịch sử.
- Sai số nhỏ không đảm bảo hệ có điều kiện tốt. Kiểm tra số điều kiện nếu kết quả nhạy với đầu vào.

## Kiểm thử

```powershell
python -m unittest discover -s tests -v
```

## Kiến trúc OOP

`matrixlab/core.py`: `Matrix` trừu tượng, `DenseMatrix` và `SparseMatrix` đóng gói dữ liệu. `MatrixOperation` là giao diện Strategy; các lớp phân rã, trị riêng, giải hệ và phép toán cơ bản thực thi đa hình. `CalculationResult` tách kết quả khỏi giao diện.

`matrixlab/storage.py`: `MatrixFileService` chịu trách nhiệm nhập/xuất và tuần tự hóa phiên.

`matrixlab/app.py`: `MatrixEditor`, `MatrixTableModel`, `CalculationWorker` và `MainWindow` phụ trách tương tác, trình bày và điều phối. SciPy/NumPy thực hiện thuật toán số, mã dự án quản lý nghiệp vụ và kiểm chứng.

## Nguồn

- https://docs.scipy.org/doc/scipy/reference/linalg.html
- https://docs.scipy.org/doc/scipy/reference/sparse.linalg.html
- https://numpy.org/doc/
- https://doc.qt.io/qtforpython-6/
- https://matplotlib.org/stable/

Thư viện được cài qua trình quản lý gói, không sao chép mã nguồn thư viện vào dự án. Khi phân phối bản đóng gói cần kèm thông báo giấy phép của các phụ thuộc.
