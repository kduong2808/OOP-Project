"""Numerical core, independent of Tkinter and persistence."""
import time

import numpy as np


def lu(a):
    a = np.asarray(a, dtype=complex if np.iscomplexobj(a) else float)
    m,n = a.shape
    r = min(m,n)
    u = a.copy()
    l = np.eye(m,r,dtype=a.dtype)
    perm = np.arange(m)
    steps = []
    for j in range(r):
        p = j + np.argmax(abs(u[j:,j]))
        if u[p,j] == 0:
            continue
        if p != j:
            u[[p,j]] = u[[j,p]]
            l[[p,j],:j] = l[[j,p],:j]
            perm[[p,j]] = perm[[j,p]]
            steps.append(f"Đổi hàng {j+1} và {p+1}.")
        if j+1<m:
            l[j+1:,j] = u[j+1:,j]/u[j,j]
            u[j+1:,j+1:] -= l[j+1:,j,None]*u[j,j+1:]
            u[j+1:,j] = 0
        steps.append(f"Cột {j+1}: dùng pivot hàng {j+1} và khử các phần tử bên dưới.")
    return perm,l,u[:r],steps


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


def validate_inputs(op, matrix, other=None, k=0):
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
    for data in (matrix, other):
        if data is not None and (max(data.shape) > 900 or np.prod(data.shape, dtype=object) > 400_000):
            raise ValueError("Bản hiện tại tính bằng ma trận đặc: tối đa 900 hàng/cột và 400.000 ô. Dữ liệu vẫn có thể lưu hoặc xuất.")



def _calculate(op, matrix, other=None, k=0):
    validate_inputs(op, matrix, other, k)
    start=time.perf_counter()
    a=matrix.dense()
    norm=stable_norm
    scale=norm(a)
    r=min(a.shape)
    extra=""
    if op=="LU":
        perm,l,u,steps=lu(a)
        parts={"p (chỉ số từ 1)":perm+1,"L":l,"U":u}
        metrics={"Tái dựng PA = LU":ratio(norm(a[perm]-l@u),scale)}
        if max(a.shape)<=8:
            extra="\n".join(steps)
    elif op=="Cholesky":
        if a.shape[0]!=a.shape[1] or not np.allclose(a,a.conj().T,rtol=1e-12,atol=0):
            raise ValueError("Cholesky yêu cầu ma trận Hermitian vuông.")
        l=np.linalg.cholesky(a)
        parts={"L":l,"Lᴴ":l.conj().T}
        metrics={"Tái dựng A = LLᴴ":ratio(norm(a-l@l.conj().T),scale)}
        extra="Kiểm tra ma trận Hermitian. Tìm L tam giác dưới với đường chéo dương. Kiểm chứng bằng tích LLᴴ."
    elif op=="QR":
        q,rr=np.linalg.qr(a,mode="reduced")
        parts={"Q":q,"R":rr}
        metrics={"Tái dựng":ratio(norm(a-q@rr),scale),"Trực chuẩn Q":float(norm(q.conj().T@q-np.eye(r)))}
    elif op=="SVD":
        u,s,vh=np.linalg.svd(a,full_matrices=False)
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
            x=np.linalg.solve(a,b) if op=="Giải AX = B" else np.linalg.lstsq(a,b,rcond=None)[0]
            err=a@x-b
            parts={"Nghiệm X":x}
            metrics={"Phần dư chuẩn hóa":ratio(norm(err),scale*norm(x)+norm(b))}
            if op=="Bình phương tối thiểu":
                metrics["Điều kiện tối ưu"]=ratio(norm(a.conj().T@err),scale*(scale*norm(x)+norm(b)))
        elif op=="Thống kê":
            parts={"Chuẩn Frobenius":scale,"Hạng":np.linalg.matrix_rank(a),"nnz":matrix.nnz}
        else:
            if op in ("A + B","A − B") and a.shape!=b.shape:
                raise ValueError("Cộng và trừ yêu cầu cùng kích thước.")
            fn={"A + B":lambda:a+b,"A − B":lambda:a-b,"A × B":lambda:a@b,
                "Chuyển vị":lambda:a.T,"Liên hợp chuyển vị":lambda:a.conj().T,
                "Nghịch đảo":lambda:np.linalg.inv(a),"Giả nghịch đảo":lambda:np.linalg.pinv(a)}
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


def calculate(op, matrix, other=None, k=0):
    """Compute with finite-result checks; never turn overflow into a success metric."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _calculate(op, matrix, other, k)
    except FloatingPointError as exc:
        raise ValueError("Phép tính vượt miền số; hãy chuẩn hóa dữ liệu đầu vào.") from exc
    except np.linalg.LinAlgError as exc:
        raise ValueError("Không thể thực hiện: ma trận suy biến, không xác định dương hoặc thuật toán không hội tụ.") from exc


