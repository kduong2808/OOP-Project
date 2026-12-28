"""Numerical core, independent of Tkinter and persistence."""
import time

import numpy as np
from algorithms import lu, qr_householder, cholesky_lower, solve_lu
from errors import NotConvergedError, OutOfRangeError
from jacobi import jacobi_svd, svd_least_squares, pseudoinverse, numerical_rank

DENSE_BACKENDS = {
    "LU": "LU pivot hàng (MatrixLab)",
    "QR": "Householder (MatrixLab)",
    "SVD": "Jacobi một phía (MatrixLab)",
    "Cholesky": "Cholesky (MatrixLab)",
    "Giải AX = B": "LU pivot hàng (MatrixLab)",
    "Nghịch đảo": "LU pivot hàng (MatrixLab)",
    "Giả nghịch đảo": "Jacobi một phía (MatrixLab)",
    "Bình phương tối thiểu": "Jacobi một phía (MatrixLab)",
    "Thống kê": "Jacobi một phía (MatrixLab)",
    "Trị riêng": f"NumPy {np.__version__}",
}


def stable_norm(values):
    """Scaled Euclidean/Frobenius norm avoids squaring huge or tiny inputs."""
    values = np.asarray(values)
    peak = max(float(np.max(np.abs(values.real), initial=0)),
               float(np.max(np.abs(values.imag), initial=0)))
    if peak == 0:
        return 0.0
    result = float(np.linalg.norm(values / peak) * peak)
    if not np.isfinite(result):
        raise ValueError("Chuẩn vượt miền float64; hãy chuẩn hóa dữ liệu trước khi tính.")
    return result


def ratio(num, den):
    if not np.isfinite(num) or not np.isfinite(den):
        raise ValueError("Không thể kiểm chứng sai số hữu hạn; hãy chuẩn hóa dữ liệu.")
    return float(num / den) if den else (0.0 if not num else float("inf"))


def validate_inputs(op, matrix, other=None, k=0, *, dense=True):
    supported = {"LU", "QR", "SVD", "Trị riêng", "Giải AX = B", "Bình phương tối thiểu",
                 "A + B", "A − B", "A × B", "Chuyển vị", "Liên hợp chuyển vị",
                 "Thống kê", "Nghịch đảo", "Giả nghịch đảo", "Cholesky"}
    if op not in supported:
        raise ValueError("Phép tính chưa được hỗ trợ.")
    m, n = matrix.shape
    if op in ("Cholesky", "Trị riêng", "Giải AX = B", "Nghịch đảo") and m != n:
        raise ValueError(f"{op} yêu cầu ma trận A vuông.")
    if op in ("SVD", "Trị riêng") and (type(k) is not int or not 0 <= k <= min(m, n)):
        raise ValueError(f"k phải là số nguyên từ 0 đến {min(m, n)}.")
    if op in ("Giải AX = B", "Bình phương tối thiểu", "A + B", "A − B", "A × B"):
        if other is None:
            raise ValueError("Hãy chọn ma trận B từ danh mục.")
        if op in ("A + B", "A − B") and matrix.shape != other.shape:
            raise ValueError("Cộng và trừ yêu cầu A và B cùng kích thước.")
        if op == "A × B" and n != other.shape[0]:
            raise ValueError("Số cột của A phải bằng số hàng của B.")
        if op in ("Giải AX = B", "Bình phương tối thiểu") and m != other.shape[0]:
            raise ValueError("Số hàng của B phải bằng số hàng của A.")
    if not dense:
        return
    for data in (matrix, other):
        if data is not None and (max(data.shape) > 900 or np.prod(data.shape, dtype=object) > 400_000):
            raise ValueError("Chế độ tính đặc nhận tối đa 900 hàng/cột và 400.000 ô. Dữ liệu vẫn có thể lưu hoặc xuất.")



def _calculate(op, matrix, other=None, k=0, *, capture=None):
    validate_inputs(op, matrix, other, k)
    start=time.perf_counter()
    a=matrix.dense()
    norm=stable_norm
    scale=norm(a)
    r=min(a.shape)
    extra=""
    if op=="LU":
        perm,l,u,steps=lu(a, capture=capture)
        parts={"p (chỉ số từ 1)":perm+1,"L":l,"U":u}
        metrics={"Tái dựng PA = LU":ratio(norm(a[perm]-l@u),scale)}
        if max(a.shape)<=8:
            extra="\n".join(steps)
    elif op=="Cholesky":
        if a.shape[0]!=a.shape[1] or not np.allclose(a,a.conj().T,rtol=1e-12,atol=0):
            raise ValueError("Cholesky yêu cầu ma trận Hermitian vuông.")
        l=cholesky_lower(a, capture=capture)
        parts={"L":l,"Lᴴ":l.conj().T}
        metrics={"Tái dựng A = LLᴴ":ratio(norm(a-l@l.conj().T),scale)}
        extra="Kiểm tra ma trận Hermitian. Tìm L tam giác dưới với đường chéo dương. Kiểm chứng bằng tích LLᴴ."
    elif op=="QR":
        q,rr=qr_householder(a, capture=capture)
        parts={"Q":q,"R":rr}
        metrics={"Tái dựng":ratio(norm(a-q@rr),scale),"Trực chuẩn Q":float(norm(q.conj().T@q-np.eye(r)))}
    elif op=="SVD":
        u,s,vh=jacobi_svd(a)
        if not 0<=k<=r:
            raise ValueError(f"SVD yêu cầu 0 ≤ k ≤ {r}.")
        limit=k or r
        u,s,vh=u[:,:limit],s[:limit],vh[:limit]
        parts={"U":u,"Giá trị kỳ dị":s,"Vᴴ":vh}
        residual=ratio(norm(a-(u*s)@vh),scale)
        metrics={"Sai số xấp xỉ" if limit<r else "Tái dựng":residual,
                 "Phần dư bộ ba":max(ratio(norm(a@vh.conj().T-u*s),scale),ratio(norm(a.conj().T@u-vh.conj().T*s),scale)),
                 "Trực chuẩn U":float(norm(u.conj().T@u-np.eye(limit))),
                 "Trực chuẩn V":float(norm(vh@vh.conj().T-np.eye(limit)))}
    elif op=="Trị riêng":
        if a.shape[0]!=a.shape[1]:
            raise ValueError("Trị riêng yêu cầu ma trận vuông.")
        s,v = np.linalg.eigh(a) if np.array_equal(a,a.conj().T) else np.linalg.eig(a)
        if not 0<=k<=len(s):
            raise ValueError(f"Trị riêng yêu cầu 0 ≤ k ≤ {len(s)}.")
        order=np.argsort(-abs(s),kind="stable")[:k or len(s)]
        s,v=s[order],v[:,order]
        parts={"Trị riêng":s,"Vector riêng":v}
        metrics={"Phần dư lớn nhất":max(ratio(norm(a@col-val*col),(scale+abs(val))*norm(col)) for val,col in zip(s,v.T))}
    else:
        b=other.dense() if other is not None else None
        if op in ("Giải AX = B","Bình phương tối thiểu","A + B","A − B","A × B") and b is None:
            raise ValueError("Hãy chọn ma trận B.")
        metrics={}
        if op in ("Giải AX = B","Bình phương tối thiểu"):
            x=solve_lu(a,b,capture=capture) if op=="Giải AX = B" else svd_least_squares(a,b)[0]
            err=a@x-b
            parts={"Nghiệm X":x}
            metrics={"Phần dư chuẩn hóa":ratio(norm(err),scale*norm(x)+norm(b))}
            if op=="Bình phương tối thiểu":
                metrics["Điều kiện tối ưu"]=ratio(norm(a.conj().T@err),scale*(scale*norm(x)+norm(b)))
        elif op=="Thống kê":
            parts={"Chuẩn Frobenius":scale,"Hạng":numerical_rank(jacobi_svd(a)[1], a.shape),"nnz":matrix.nnz}
        else:
            if op in ("A + B","A − B") and a.shape!=b.shape:
                raise ValueError("Cộng và trừ yêu cầu cùng kích thước.")
            fn={"A + B":lambda:a+b,"A − B":lambda:a-b,"A × B":lambda:a@b,
                "Chuyển vị":lambda:a.T,"Liên hợp chuyển vị":lambda:a.conj().T,
                "Nghịch đảo":lambda:solve_lu(a,np.eye(a.shape[0])),"Giả nghịch đảo":lambda:pseudoinverse(a)}
            z=fn[op]()
            parts={"Kết quả":z}
            if op=="Nghịch đảo":
                metrics={"Phần dư":float(norm(a@z-np.eye(a.shape[0])))}
            elif op=="Giả nghịch đảo":
                az,za=a@z,z@a
                metrics={"AA⁺A":ratio(norm(az@a-a),scale),"A⁺AA⁺":ratio(norm(za@z-z),norm(z)),
                         "Hermitian AA⁺":float(norm(az-az.conj().T)),"Hermitian A⁺A":float(norm(za-za.conj().T))}
    if any(not np.all(np.isfinite(x)) for x in parts.values()):
        raise ValueError("Kết quả vượt miền số hữu hạn.")
    if any(not np.isfinite(value) for value in metrics.values()):
        raise ValueError("Chỉ số kiểm chứng không hữu hạn; hãy chuẩn hóa dữ liệu.")
    return parts,metrics,extra,(time.perf_counter()-start)*1000


def calculate(op, matrix, other=None, k=0, *, capture=None):
    """Compute with finite-result checks; never turn overflow into a success metric."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _calculate(op, matrix, other, k, capture=capture)
    except FloatingPointError as exc:
        raise OutOfRangeError("Phép tính vượt miền số; hãy chuẩn hóa dữ liệu đầu vào.") from exc
    except np.linalg.LinAlgError as exc:
        raise NotConvergedError("Không thể thực hiện: ma trận suy biến, không xác định dương hoặc thuật toán không hội tụ.") from exc


