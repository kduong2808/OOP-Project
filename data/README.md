# Dữ liệu đi kèm MatrixLab

| Thư mục | Nội dung | Cách dùng |
| --- | --- | --- |
| `cau_hinh/config.json` | Dung sai, giới hạn bước, bốn cỡ N, seed 42 và sáu mẫu của phòng thí nghiệm | Phòng thí nghiệm CG/SD → **Nạp cấu hình** |
| `he_mau/*.matrixlab` | Sáu hệ A, b sinh từ cấu hình trên | Bàn tính web → **Mở dự án**; bản desktop → **Mở phiên…** |
| `he_mau/*_nghiem_chuan.csv` | Nghiệm chuẩn x* của từng hệ, b = A·x* | So với nghiệm chương trình trả về |
| `ca_chuan/K01` … `K08.matrixlab` | Tám ca chuẩn có đáp số tính tay | Mở như trên, so với `ca_chuan/dap_an.csv` |
| `ma_tran/poisson_16x16.mtx` | Ma trận Poisson hai chiều, 256 ẩn, 1.216 phần tử khác 0 | Nhập vào ô A để thử LU thưa |
| `ma_tran/poisson_32x32.mtx` | Ma trận Poisson hai chiều, 1.024 ẩn | LU thưa trên web từ chối vì vượt ngân sách (ca L06) |

Dữ liệu khác nằm cạnh mã dùng nó: số liệu các phép đo ở `benchmarks/results/*.csv`, ảnh mẫu của phần nén ảnh ở `sites/matrixlab-web/dist/assets/svd-sample-folds.png`.

Tạo lại toàn bộ thư mục này từ thư mục gốc của dự án:

```powershell
node data/tao_he_mau.mjs
python data/tao_ca_chuan.py
```
