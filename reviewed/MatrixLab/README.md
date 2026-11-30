# MatrixLab

Ứng dụng desktop Python dùng Tkinter và NumPy để thực hành đại số tuyến tính. Từ thư mục MatrixLab, chạy `python app.py`. Nếu cần cài NumPy, dùng `python -m pip install numpy`. Lệnh `python smoke.py` kiểm tra các phép tính và các nút trên cửa sổ Windows.

### Thanh công cụ

| Lệnh | Tác dụng |
|---|---|
| Dự án mới, Mở dự án, Lưu dự án | Tạo, mở hoặc lưu tệp `.matrixlab`. Dự án lưu danh mục, lịch sử phép tính và cả ma trận đang nhập. Dùng Ctrl+N, Ctrl+O, Ctrl+S. |
| Nhập ma trận | Thêm ma trận từ tệp vào danh mục và mở để sửa. Nếu trùng tên, ứng dụng thêm hậu tố. |
| Xuất ma trận | Ghi ma trận đang nhập ra CSV, MTX dạng tọa độ hoặc NPZ. |
| Xuất báo cáo | Ghi phiên đang xem ra HTML hoặc CSV, gồm đầu vào, tham số, bản xem trước kết quả, sai số và thời gian. Có thể chọn phiên cũ trong tab Dự án. |
| Sao chép, Dán, Dán vùng | Sao chép hoặc thay cả ma trận. Để dán một vùng từ bảng tính, chọn ô góc trên bên trái rồi bấm **Dán vùng**. Nếu dữ liệu sai hoặc vượt lưới, ứng dụng giữ nguyên các ô. |
| Xóa ô, Mở rộng | Đặt ô đang chọn về 0 hoặc mở rộng vùng nhập. Bấm **Thu gọn** để trả lại bố cục. |
| Giải, Hủy | Chạy phép tính bằng Ctrl+Enter. Bấm **Hủy** hoặc Esc để dừng sau khi xác nhận. |
| Lưu thành ma trận, Xuất kết quả | Chọn một thành phần như L, U, Q hoặc vector trị riêng. Dữ liệu đầy đủ được lưu vào danh mục hoặc xuất ra tệp, kể cả khi phần hiển thị đã làm tròn. Vector được xuất dưới dạng cột. |

Chọn phép tính ở thanh bên trái. Với phép tính hai đầu vào, chọn B từ danh mục. **Lưu A** cập nhật ma trận trong danh mục để dùng lại làm B. Có thể kéo đường phân cách để đổi kích thước các vùng. Dùng Ctrl+Shift+“+” hoặc Ctrl+Shift+“−” để đổi cỡ chữ và Ctrl+0 để về mặc định.

### Tệp ma trận

- CSV đặc dùng một dòng cho mỗi hàng. CSV thưa do MatrixLab xuất bắt đầu bằng `# MatrixLab COO`, tiếp theo là `số_hàng,số_cột`, rồi mỗi dòng là `hàng,cột,giá_trị`. Với tệp thưa cùng quy ước và thiếu dòng đánh dấu, dùng đuôi `.coo.csv`. Chỉ số bắt đầu từ 1.
- MTX dùng dạng tọa độ. Khi nhập, ứng dụng đọc giá trị thực, nguyên, phức và pattern, đồng thời khôi phục nửa còn lại của ma trận có khai báo đối xứng. [Định dạng Matrix Market](https://math.nist.gov/MatrixMarket/formats.html)
- NPZ nhận một mảng số đặc hoặc ma trận thưa theo bố cục COO. Lệnh xuất giữ biểu diễn đặc hoặc thưa của đầu vào.

### Phạm vi tính toán

Ma trận thưa được lưu và trao đổi dưới dạng COO. Các phép phân rã và giải hệ dùng NumPy trên ma trận đặc, giới hạn tối đa 900 hàng hoặc cột và 400.000 ô. Với SVD và trị riêng, tham số k chọn số thành phần sau khi tính phổ. Khi mở dự án từ phiên bản cũ chỉ có bản xem trước, có thể đọc lịch sử và báo cáo. Chạy lại phép tính để lưu hoặc xuất từng thành phần.
