"""Shared desktop design tokens and operation-specific help."""

COLORS = {
    "background": "#f1f5f9", "surface": "#ffffff", "text": "#172b4d",
    "muted": "#475569", "border": "#94a3b8", "primary": "#1e40af",
    "primary_hover": "#1e3a8a", "selected": "#dbeafe", "input": "#f8fafc",
    "error": "#b91c1c", "success": "#166534", "disabled": "#64748b",
}

OPERATION_HELP = {
    "LU": "Phân rã có chọn pivot: P·A = L·U. Hiện bước khử cho ma trận tối đa 8 × 8.",
    "QR": "Phân rã rút gọn A = Q·R; kiểm tra tái dựng và tính trực chuẩn của Q.",
    "Cholesky": "A phải vuông, Hermitian và xác định dương. Kết quả: A = L·Lᴴ.",
    "SVD": "k = 0: toàn bộ thành phần; k > 0: giữ k giá trị kỳ dị lớn nhất. Vẫn tính toàn phổ bằng NumPy.",
    "Trị riêng": "A phải vuông. k = 0: toàn phổ; k > 0: giữ k trị riêng có môđun lớn nhất, sau khi tính toàn phổ.",
    "Giải AX = B": "A vuông, không suy biến. Số hàng của B bằng số hàng của A; B có thể có nhiều cột.",
    "Bình phương tối thiểu": "Số hàng A và B phải bằng nhau. Trả nghiệm chuẩn nhỏ nhất khi nghiệm không duy nhất.",
    "A + B": "A và B phải có cùng số hàng và số cột.",
    "A − B": "A và B phải có cùng số hàng và số cột.",
    "A × B": "Số cột của A phải bằng số hàng của B.",
    "Chuyển vị": "Đổi hàng thành cột: Aᵀ. Không liên hợp các phần tử phức.",
    "Liên hợp chuyển vị": "Đổi hàng thành cột và liên hợp từng phần tử: Aᴴ.",
    "Thống kê": "Chuẩn Frobenius, hạng số và số phần tử khác 0. Hạng số dùng ngưỡng mặc định NumPy.",
    "Nghịch đảo": "A phải vuông, không suy biến. Ma trận gần suy biến có thể cho kết quả kém chính xác.",
    "Giả nghịch đảo": "Giả nghịch đảo Moore–Penrose cho cả ma trận chữ nhật hoặc thiếu hạng.",
}


def apply_theme(root, fonts, style):
    """Apply one light, keyboard-friendly theme without external font downloads."""
    c = COLORS
    root.configure(bg=c["background"])
    style.configure(".", font=fonts["ui"])
    style.configure("TFrame", background=c["surface"])
    style.configure("TLabel", background=c["surface"], foreground=c["text"])
    style.configure("Muted.TLabel", foreground=c["muted"])
    style.configure("Error.TLabel", foreground=c["error"])
    style.configure("TButton", padding=(10, 7), background=c["input"], foreground=c["text"])
    style.map("TButton", background=[("active", c["selected"])],
              foreground=[("disabled", c["disabled"])])
    style.configure("Accent.TButton", background=c["primary"], foreground="white", padding=(16, 9))
    style.map("Accent.TButton", background=[("disabled", c["disabled"]), ("active", c["primary_hover"])],
              foreground=[("disabled", "white"), ("!disabled", "white")])
    style.configure("Nav.TFrame", background=c["input"])
    style.configure("Nav.TLabel", background=c["input"], foreground=c["muted"])
    style.configure("Nav.TRadiobutton", background=c["input"], foreground=c["text"], padding=(8, 8))
    style.map("Nav.TRadiobutton", background=[("selected", c["selected"]), ("active", c["background"])])
    style.configure("TEntry", padding=5, fieldbackground=c["surface"])
    style.configure("Cell.TEntry", padding=7, fieldbackground=c["input"])
    style.configure("Invalid.Cell.TEntry", fieldbackground="#fef2f2", foreground=c["error"])
    style.configure("Invalid.TEntry", fieldbackground="#fef2f2", foreground=c["error"])
    style.configure("Invalid.TSpinbox", fieldbackground="#fef2f2", foreground=c["error"])
    style.configure("TCombobox", padding=5)
    style.configure("TSpinbox", padding=4)
    style.configure("TCheckbutton", background=c["surface"], foreground=c["text"], padding=4)
    style.configure("TNotebook", background=c["surface"], borderwidth=0)
    style.configure("TNotebook.Tab", padding=(12, 7))
    style.map("TNotebook.Tab", background=[("selected", c["selected"])],
              foreground=[("selected", c["primary"])])
    style.configure("TPanedwindow", background=c["background"], sashthickness=9)
    style.configure("Horizontal.TProgressbar", background=c["primary"], troughcolor=c["selected"])

