"""Contract between the calculator (direct solvers) and the lab (iterative solvers).

SolverComparison knows only LinearSolver. Solvers from either subsystem are passed in,
so adding a method means adding a class, not editing the comparison.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import cached_property
import time

import numpy as np

from algorithms import cholesky_lower
from computations import stable_norm


class LinearProblem:
    """AX = B with A square and B matching its rows. Arrays are private read-only copies."""

    def __init__(self, a, b):
        if a.shape[0] != a.shape[1] or b is None or b.shape[0] != a.shape[0]:
            raise ValueError("So sánh cần A vuông và B có cùng số hàng với A.")
        self.a, self.b = a.copy(), b.copy()
        self.a.flags.writeable = False
        self.b.flags.writeable = False

    @cached_property
    def positive_definite(self):
        tolerance = 1e-12 * np.max(abs(self.a))
        if np.max(abs(self.a - self.a.conj().T)) > tolerance:
            return False
        try:
            cholesky_lower(self.a)
        except ValueError:
            return False
        return True

    def relative_residual(self, x):
        return stable_norm(self.a @ x - self.b) / (stable_norm(self.b) or 1.0)


@dataclass(frozen=True)
class SolveReport:
    solution: np.ndarray
    steps: int | None = None  # None: direct method
    converged: bool = True


class LinearSolver(ABC):
    """Solve a LinearProblem.

    Before solve(): refusal(problem) is None.
    After solve(): the solution has shape (n, columns of B) and the problem is unchanged;
    converged is False when an iterative method stopped at its step limit.
    """
    name = ""

    def refusal(self, problem):
        """Reason this method cannot run on the problem, or None."""
        return None

    @abstractmethod
    def solve(self, problem): ...


class SolverComparison:
    """Run injected solvers on one problem under the same checks and timing."""

    def __init__(self, solvers):
        self._solvers = tuple(solvers)
        names = [solver.name for solver in self._solvers]
        if not names or len(set(names)) != len(names):
            raise ValueError("Phép so sánh cần ít nhất một phương pháp và tên không trùng.")

    def run(self, problem):
        parts, metrics = {}, {}
        details = ["Cùng A, B và độ chính xác. Phần dư là ‖AX − B‖F / ‖B‖F (chuẩn tuyệt đối nếu B = 0).",
                   "CG/SD bắt đầu từ X = 0. Số vòng lấy giá trị lớn nhất trong các cột B."]
        for solver in self._solvers:
            name, refusal = solver.name, solver.refusal(problem)
            if refusal:
                details.append(f"{name}: {refusal}")
                continue
            try:
                start = time.perf_counter()
                report = solver.solve(problem)
                elapsed = (time.perf_counter() - start) * 1000
                residual = problem.relative_residual(report.solution)
            except (ValueError, FloatingPointError) as error:
                details.append(f"{name}: {error}")
                continue
            parts[f"Nghiệm X · {name}"] = report.solution
            metrics[f"{name} · phần dư"] = residual
            step_info = "giải trực tiếp" if report.steps is None else (
                f"{report.steps} vòng, {'hội tụ' if report.converged else 'chưa hội tụ; nghiệm gần đúng'}")
            details.append(f"{name}: {elapsed:.3f} ms · phần dư {residual:.3e} · {step_info}.")
        return parts, metrics, "\n".join(details)
