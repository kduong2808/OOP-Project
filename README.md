# MatrixLab — Linear Algebra Studio

Bài tập lớn học phần Lập trình hướng đối tượng (MI4090), nhóm 52. Ứng dụng đại số tuyến tính gồm bản web (Bàn tính, Phòng thí nghiệm) và bản desktop Python.

## Khởi chạy

Yêu cầu Python 3.11 trở lên. Mở PowerShell tại thư mục này.

Bản desktop:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Bản web chạy tại máy (lần đầu cần Internet để tải Pyodide và NumPy):

```powershell
python -m http.server 8766 --bind 127.0.0.1 --directory sites/matrixlab-web/dist
```

Sau đó mở `http://127.0.0.1:8766/`. Trên Windows có thể mở bản desktop bằng `start.bat` nếu đã cài thư viện vào Python của máy.

## Cấu trúc thư mục

| Thư mục | Nội dung |
| --- | --- |
| `matrixlab/` | Bản desktop: `core.py` (nghiệp vụ), `storage.py` (tệp), `app.py` (giao diện) |
| `sites/matrixlab-web/dist/python/` | Lõi tính toán của bản web, chạy trong Web Worker |
| `sites/matrixlab-web/dist/lab/` | Phòng thí nghiệm CG/SD, tấm nhiệt, nén ảnh |
| `sites/matrixlab-web/*.py`, `*.mjs` | Kiểm thử bản web |
| `tests/` | Kiểm thử bản desktop |
| `data/` | Cấu hình, sáu hệ mẫu, tám ca chuẩn, hai ma trận Poisson (xem `data/README.md`) |
| `benchmarks/` | Chương trình đo và số liệu đo dùng trong báo cáo |
| `docs/` | Tài liệu thiết kế và script dựng báo cáo |
| `reviewed/MatrixLab/` | Bản Tkinter đầu tiên, giữ để đối chiếu |

## Chức năng bản desktop

- LU (A = PLU), QR rút gọn, SVD rút gọn và phổ giá trị kỳ dị.
- Trị riêng/vector riêng phức; ma trận thưa trả một phần trị riêng môđun lớn nhất.
- Giải hệ trực tiếp và bình phương tối thiểu, nhiều vế phải.
- Cộng, trừ, nhân, chuyển vị, nghịch đảo, giả nghịch đảo, hạng, định thức, số điều kiện.
- Ma trận đặc và CSR; nhập/xuất CSV, Matrix Market, NPZ.
- Trực quan độ lớn phần tử và cấu trúc ma trận thưa.
- Lưu/mở phiên A, B và phép toán; lịch sử 20 kết quả trong phiên chạy.
- Luồng tính toán nền, kiểm tra đầu vào và sai số tái tạo/phần dư.

Nhập mỗi hàng trên một dòng; số cách nhau bằng khoảng trắng hoặc dấu phẩy. Dùng dấu chấm thập phân và `j` cho số phức. Mặc định A và B có nghiệm hệ X = [1,1,1]ᵀ.

## Giới hạn có chủ đích của bản desktop

- LU/QR/SVD, nghịch đảo và thống kê dùng bộ giải đặc; chuyển từ CSR cần xác nhận. Không chuyển ma trận trên một triệu ô sang dạng đặc.
- Bảng kết quả hiển thị tối đa 500 hàng × 100 cột; xuất tệp giữ toàn bộ kết quả.
- Nhập văn bản chỉnh sửa trực tiếp tối đa 2500 ô cho dữ liệu nạp/tạo; ma trận lớn nạp từ tệp hoặc dùng bộ tạo.
- Không hủy cưỡng bức tác vụ tính toán đang chạy; đợi hoàn tất trước khi đóng ứng dụng.
- Lịch sử kết quả chỉ tồn tại trong bộ nhớ. Tệp phiên lưu đầu vào, không lưu lịch sử.
- Sai số nhỏ không đảm bảo hệ có điều kiện tốt. Kiểm tra số điều kiện nếu kết quả nhạy với đầu vào.

## Kiểm thử

```powershell
python -m unittest tests.test_core -v              # lõi desktop, 10 ca
python sites/matrixlab-web/test_web.py             # lõi web, 23 ca
python sites/matrixlab-web/test_units.py           # từng lớp của Bàn tính U01–U12
python sites/matrixlab-web/test_cases.py           # ca chuẩn K01–K08, ca lỗi L01–L07
python sites/matrixlab-web/test_contract.py        # hợp đồng bộ giải H, hợp đồng lỗi E, phép thử thưa S
python sites/matrixlab-web/test_custom.py          # bộ giải do người dùng viết T01–T12
node --test sites/matrixlab-web/test_lab.mjs       # phòng thí nghiệm C01–C14, L08
node sites/matrixlab-web/test_editor.mjs           # bảng nhập ma trận
python tests/ui_smoke.py                           # mở cửa sổ desktop, tính SVD, vẽ biểu đồ
python kiem_tra_cay_loi.py                         # cố ý sửa sai 12 chỗ trên bản sao, kiểm thử phải phát hiện
```

`test_cases.py` và `test_contract.py` chạy cả lõi web và lõi desktop. Kiểm thử JavaScript cần Node.js.

## Phép đo

```powershell
node benchmarks/lab_runs.mjs            # số bước CG/SD theo số điều kiện, so với cận lý thuyết
python benchmarks/common_benchmark.py   # LU, QR, CG, SD trên cùng hệ
python benchmarks/probe_detection.py    # phép thử ba vector của ma trận thưa
node benchmarks/lab_times.mjs           # thời gian CG/SD: sáu mẫu, năm số điều kiện, bốn lưới nhiệt
python benchmarks/direct_times.py       # thời gian LU, QR, Cholesky, SVD, giải hệ; web và desktop
```

Kết quả ghi vào `benchmarks/results`.

## Kiến trúc OOP

`matrixlab/core.py`: `Matrix` trừu tượng, `DenseMatrix` và `SparseMatrix` đóng gói dữ liệu. `MatrixOperation` là giao diện Strategy; các lớp phân rã, trị riêng, giải hệ và phép toán cơ bản thực thi đa hình. `CalculationResult` tách kết quả khỏi giao diện.

`matrixlab/storage.py`: `MatrixFileService` chịu trách nhiệm nhập/xuất và tuần tự hóa phiên.

Mã lỗi của desktop, web Python và phòng thí nghiệm dùng chung một bảng tám mã; `test_contract.py` kiểm tra ba bảng trùng nhau.

`matrixlab/app.py`: `MatrixEditor`, `MatrixTableModel`, `CalculationWorker` và `MainWindow` phụ trách tương tác, trình bày và điều phối. SciPy/NumPy thực hiện thuật toán số, mã dự án quản lý nghiệp vụ và kiểm chứng.

## Nguồn

- https://docs.scipy.org/doc/scipy/reference/linalg.html
- https://docs.scipy.org/doc/scipy/reference/sparse.linalg.html
- https://numpy.org/doc/
- https://doc.qt.io/qtforpython-6/
- https://matplotlib.org/stable/

Thư viện được cài qua trình quản lý gói, không sao chép mã nguồn thư viện vào dự án. Khi phân phối bản đóng gói cần kèm thông báo giấy phép của các phụ thuộc.
