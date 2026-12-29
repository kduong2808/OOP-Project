class MySolver(LinearSolver):
    name = "Của tôi"

    def solve(self, problem):
        a, b = problem.a, problem.b   # A vuông, B cùng số hàng; chỉ đọc
        x = np.zeros_like(b, dtype=np.result_type(a, b, float))

        # Viết thuật toán ở đây.

        # Số vòng là None nếu giải trực tiếp.
        return SolveReport(x, None, True)
