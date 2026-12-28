"""Direct methods of the calculator subsystem, behind the shared LinearSolver contract."""
import numpy as np

from algorithms import qr_householder, solve_lu
from errors import SingularSystemError
from solver_contract import LinearSolver, SolveReport


class LUSolver(LinearSolver):
    name = "LU"

    def solve(self, problem):
        return SolveReport(solve_lu(problem.a, problem.b))


class QRSolver(LinearSolver):
    name = "QR"

    def solve(self, problem):
        a = problem.a
        q, upper = qr_householder(a)
        projected = q.conj().T @ problem.b
        tolerance = np.finfo(float).eps * max(a.shape) * np.max(abs(a))
        if np.any(abs(np.diag(upper)) <= tolerance):
            raise SingularSystemError("Hệ suy biến hoặc gần suy biến.")
        x = np.zeros_like(projected)
        for row in range(len(a) - 1, -1, -1):
            x[row] = (projected[row] - upper[row, row + 1:] @ x[row + 1:]) / upper[row, row]
        return SolveReport(x)
