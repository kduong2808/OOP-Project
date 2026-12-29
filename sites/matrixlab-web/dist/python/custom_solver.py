"""Run a LinearSolver written by the user next to the built-in solvers.

The comparison is unchanged: user code only has to honour the LinearSolver contract.
"""
from contextlib import redirect_stdout
import inspect
import io
import traceback

import numpy as np

from errors import MatrixLabError
from solver_contract import LinearProblem, LinearSolver, SolveReport, SolverComparison

FILENAME = "<thuật toán của bạn>"
MAX_SOURCE = 20_000
MAX_SOLVERS = 4
MAX_OUTPUT = 2_000


class CustomCodeError(MatrixLabError):
    """The user's code could not be loaded, failed, or broke the contract."""


def describe_failure(error):
    """One line with the line number inside the user's code, when there is one."""
    if isinstance(error, SyntaxError) and error.filename == FILENAME:
        return f"Dòng {error.lineno}: sai cú pháp ({error.msg})."
    lines = [frame.lineno for frame in traceback.extract_tb(error.__traceback__) if frame.filename == FILENAME]
    where = f"Dòng {lines[-1]}: " if lines else ""
    if isinstance(error, (FloatingPointError, OverflowError)):
        return f"{where}giá trị vượt miền số; thuật toán có thể đã phân kỳ hoặc chia cho 0."
    return f"{where}{type(error).__name__}: {error}"


class BoundedOutput(io.StringIO):
    """Keep only the first characters printed by the user's code."""

    def write(self, text):
        super().write(text[:max(0, MAX_OUTPUT - self.tell())])
        return len(text)


class CheckedSolver(LinearSolver):
    """Decorator: give the user's solver its own copy of A, B and check what it returns."""

    def __init__(self, solver):
        if not isinstance(solver.name, str) or not 1 <= len(solver.name.strip()) <= 32:
            raise CustomCodeError(f"{type(solver).__name__} cần thuộc tính name từ 1 đến 32 ký tự.")
        self._solver = solver
        self.name = solver.name.strip()
        self.error = None

    def _call(self, action):
        try:
            return action()
        except MemoryError as error:
            self.error = CustomCodeError(f"{self.name}: hết bộ nhớ.")
            raise self.error from error
        except (Exception, SystemExit) as error:
            self.error = CustomCodeError(f"{self.name}: {describe_failure(error)}")
            raise self.error from error

    def refusal(self, problem):
        reason = self._call(lambda: self._solver.refusal(LinearProblem(problem.a, problem.b)))
        return None if reason is None else str(reason)

    def solve(self, problem):
        report = self._call(lambda: self._solver.solve(LinearProblem(problem.a, problem.b)))
        return self._call(lambda: self._checked(report, problem))

    @staticmethod
    def _checked(report, problem):
        if not isinstance(report, SolveReport):
            raise CustomCodeError("solve() phải trả về SolveReport(nghiệm, số_vòng, hội_tụ).")
        solution = np.asarray(report.solution)
        if solution.shape != problem.b.shape:
            raise CustomCodeError(f"nghiệm có kích thước {solution.shape}, cần {problem.b.shape} như B.")
        if solution.dtype.kind not in "iufc" or not np.isfinite(solution).all():
            raise CustomCodeError("nghiệm phải gồm các số hữu hạn.")
        steps = report.steps
        if steps is not None:
            if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or steps < 0:
                raise CustomCodeError("số vòng phải là số nguyên không âm hoặc None.")
            steps = int(steps)
        return SolveReport(solution, steps, bool(report.converged))


def load_solvers(source):
    """Execute the source and wrap every concrete LinearSolver it defines."""
    if not isinstance(source, str) or not source.strip():
        raise CustomCodeError("Hãy viết một lớp kế thừa LinearSolver.")
    if len(source) > MAX_SOURCE:
        raise CustomCodeError(f"Mã nguồn dài quá {MAX_SOURCE:,} ký tự.".replace(",", "."))
    namespace = {"__name__": "custom_code", "np": np, "LinearSolver": LinearSolver, "SolveReport": SolveReport}
    try:
        exec(compile(source, FILENAME, "exec"), namespace)
        classes = [value for value in dict.fromkeys(filter(inspect.isclass, namespace.values()))
                   if issubclass(value, LinearSolver) and value.__module__ == "custom_code"
                   and not inspect.isabstract(value)]
        solvers = [value() for value in classes]
    except (Exception, SystemExit) as error:
        raise CustomCodeError(describe_failure(error)) from error
    if not solvers:
        raise CustomCodeError("Chưa thấy lớp nào kế thừa LinearSolver và có phương thức solve().")
    if len(solvers) > MAX_SOLVERS:
        raise CustomCodeError(f"Mỗi lần chạy nhận tối đa {MAX_SOLVERS} lớp.")
    return [CheckedSolver(solver) for solver in solvers]


def compare_custom(a, b, source, built_in):
    """Compare the user's solvers with the built-in ones. A failure in user code is raised."""
    problem = LinearProblem(a, b)
    output = BoundedOutput()
    with redirect_stdout(output):
        custom = load_solvers(source)
        taken = {solver.name.casefold() for solver in built_in}
        for solver in custom:
            if solver.name.casefold() in taken:
                raise CustomCodeError(f"Tên {solver.name} đã được dùng. Hãy đổi thuộc tính name.")
            taken.add(solver.name.casefold())
        parts, metrics, details = SolverComparison([*custom, *built_in]).run(problem)
    for solver in custom:
        if solver.error:
            raise solver.error
    if output.getvalue().strip():
        details += "\n\nIn ra từ mã của bạn:\n" + output.getvalue().rstrip()
    return parts, metrics, details, []
