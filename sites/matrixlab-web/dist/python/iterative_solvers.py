"""Iterative methods of the lab subsystem, behind the shared LinearSolver contract."""
from abc import abstractmethod

import numpy as np

from computations import stable_norm
from errors import NotConvergedError
from solver_contract import LinearSolver, SolveReport


class IterativeSolver(LinearSolver):
    """Common loop. Subclasses only choose the next residual and direction."""

    def __init__(self, tolerance=1e-10, limit=1000):
        if not (np.isfinite(tolerance) and tolerance > 0) or type(limit) is not int or limit < 1:
            raise ValueError("Dung sai và giới hạn bước phải dương.")
        self.tolerance, self.limit = tolerance, limit

    def refusal(self, problem):
        return None if problem.positive_definite else "cần A Hermitian xác định dương."

    @abstractmethod
    def advance(self, a, rhs, x, residual, direction, applied, alpha, squared):
        """Return the next (residual, direction, squared residual norm)."""

    def solve(self, problem):
        a, b = problem.a, problem.b
        solution = np.zeros_like(b, dtype=np.result_type(a, b))
        most_steps, converged = 0, True
        for column, rhs in enumerate(b.T):
            scale = stable_norm(rhs)
            if not scale:
                continue  # b = 0: x = 0 is exact and the residual ratio would be 0/0.
            rhs = rhs.astype(solution.dtype) / scale
            x = solution[:, column]
            residual = rhs.copy()
            direction = residual.copy()
            squared = float(np.vdot(residual, residual).real)
            for step in range(1, self.limit + 1):
                applied = a @ direction
                curvature = float(np.vdot(direction, applied).real)
                if curvature <= 0 or squared <= 0:
                    raise NotConvergedError("Bước lặp mất độ cong dương hoặc độ chính xác.", step=step)
                alpha = squared / curvature
                x += alpha * direction
                if stable_norm(rhs - a @ x) <= self.tolerance:
                    break
                residual, direction, squared = self.advance(
                    a, rhs, x, residual, direction, applied, alpha, squared)
            else:
                converged = False
            most_steps = max(most_steps, step)
            x *= scale
        return SolveReport(solution, most_steps, converged)


class ConjugateGradientSolver(IterativeSolver):
    name = "CG"

    def advance(self, a, rhs, x, residual, direction, applied, alpha, squared):
        residual = residual - alpha * applied
        updated = float(np.vdot(residual, residual).real)
        return residual, residual + (updated / squared) * direction, updated


class SteepestDescentSolver(IterativeSolver):
    name = "SD"

    def advance(self, a, rhs, x, residual, direction, applied, alpha, squared):
        residual = rhs - a @ x
        return residual, residual.copy(), float(np.vdot(residual, residual).real)
