class GaussSeidelSolver(LinearSolver):
    name = "Gauss-Seidel"

    def refusal(self, problem):
        if np.any(np.diag(problem.a) == 0):
            return "đường chéo của A có phần tử bằng 0."
        return None

    def solve(self, problem):
        a, b = problem.a, problem.b
        x = np.zeros_like(b, dtype=np.result_type(a, b, float))
        for step in range(1, 1001):
            for i in range(len(a)):
                # Dùng ngay các giá trị vừa tính ở những hàng trên.
                x[i] += (b[i] - a[i] @ x) / a[i, i]
            if problem.relative_residual(x) <= 1e-10:
                return SolveReport(x, step, True)
        return SolveReport(x, 1000, False)
