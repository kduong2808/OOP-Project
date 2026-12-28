"""Contract between the calculator (direct solvers) and the lab (iterative solvers),
the error contract of the three platforms, and the calibration of the sparse check."""
import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
PYTHON, LAB = HERE/'dist'/'python', HERE/'dist'/'lab'
sys.path.insert(0, str(PYTHON))
sys.path.insert(0, str(HERE.parents[1]))
import errors
from algorithms import cholesky_lower, lu
from bridge import respond
from direct_solvers import LUSolver, QRSolver
from iterative_solvers import ConjugateGradientSolver, SteepestDescentSolver
from matrixlab import core
from matrixlab.storage import MatrixFileService
from solver_contract import LinearProblem, LinearSolver, SolveReport, SolverComparison
from sparse_engine import PROBES, _factor_probes, _probe_vectors

ALL_SOLVERS = (LUSolver, QRSolver, ConjugateGradientSolver, SteepestDescentSolver)


def spd_problem(n=8, columns=2, complex_values=False, seed=42):
    rng = np.random.default_rng(seed)
    m = rng.normal(size=(n, n)) + (1j*rng.normal(size=(n, n)) if complex_values else 0)
    a = m @ m.conj().T/n + np.eye(n)
    expected = rng.normal(size=(n, columns))
    return LinearProblem(a, a @ expected), expected


class StubSolver(LinearSolver):
    """Stands in for a solver of the other subsystem."""

    def __init__(self, name, solution=None, *, refuse=None, error=None, steps=None, converged=True):
        self.name, self.solution, self.reason, self.error = name, solution, refuse, error
        self.steps, self.converged, self.calls = steps, converged, 0

    def refusal(self, problem):
        return self.reason

    def solve(self, problem):
        self.calls += 1
        if self.error:
            raise self.error
        return SolveReport(self.solution, self.steps, self.converged)


class SolverContractTests(unittest.TestCase):
    def test_h01_every_solver_keeps_the_contract(self):
        for solver in (cls() for cls in ALL_SOLVERS):
            for complex_values in (False, True):
                problem, expected = spd_problem(complex_values=complex_values)
                before = problem.a.copy(), problem.b.copy()
                with self.subTest(solver=solver.name, complex=complex_values):
                    self.assertIsNone(solver.refusal(problem))
                    report = solver.solve(problem)
                    self.assertEqual(report.solution.shape, problem.b.shape)
                    self.assertTrue(report.converged)
                    self.assertLess(problem.relative_residual(report.solution), 1e-9)
                    np.testing.assert_allclose(report.solution, expected, atol=1e-8)
                    np.testing.assert_array_equal(problem.a, before[0])
                    np.testing.assert_array_equal(problem.b, before[1])

    def test_h02_iterative_solver_replaces_direct_solver(self):
        """The runner is unchanged; only the injected object comes from the other subsystem."""
        problem, expected = spd_problem()
        answers = []
        for solver in (LUSolver(), ConjugateGradientSolver()):
            parts, metrics, _ = SolverComparison([solver]).run(problem)
            self.assertLess(metrics[f"{solver.name} · phần dư"], 1e-9)
            answers.append(parts[f"Nghiệm X · {solver.name}"])
        np.testing.assert_allclose(answers[0], answers[1], atol=1e-8)
        np.testing.assert_allclose(answers[0], expected, atol=1e-12)

    def test_h03_new_method_needs_no_change_to_the_runner(self):
        class CholeskySolver(LinearSolver):
            name = "Cholesky"

            def refusal(self, problem):
                return None if problem.positive_definite else "cần A Hermitian xác định dương."

            def solve(self, problem):
                factor = cholesky_lower(problem.a)
                return SolveReport(np.linalg.solve(factor.conj().T, np.linalg.solve(factor, problem.b)))

        problem, expected = spd_problem()
        parts, _, _ = SolverComparison([LUSolver(), CholeskySolver()]).run(problem)
        np.testing.assert_allclose(parts["Nghiệm X · Cholesky"], expected, atol=1e-12)

    def test_h04_runner_does_not_know_concrete_solvers(self):
        tree = ast.parse((PYTHON/"solver_contract.py").read_text(encoding="utf-8"))
        imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertTrue(imported.isdisjoint({"direct_solvers", "iterative_solvers", "extra_tools"}))
        called = {node.func.id for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertTrue(called.isdisjoint({"isinstance", "type", "issubclass"}))

    def test_h05_python_modules_have_no_import_cycle(self):
        names = {path.stem for path in PYTHON.glob("*.py")}
        graph = {}
        for name in names:
            tree = ast.parse((PYTHON/f"{name}.py").read_text(encoding="utf-8"))
            graph[name] = {node.module for node in ast.walk(tree)
                           if isinstance(node, ast.ImportFrom)} & names
        while graph:
            leaves = {name for name, uses in graph.items() if not uses}
            self.assertTrue(leaves, f"import cycle among {sorted(graph)}")
            graph = {name: uses - leaves for name, uses in graph.items() if name not in leaves}

    # Calculator side, with the lab's solvers replaced.
    def test_h06_runner_with_stub_iterative_solver(self):
        problem, expected = spd_problem()
        stub = StubSolver("CG", expected, steps=7, converged=False)
        refused = StubSolver("SD", refuse="không phù hợp.")
        parts, metrics, details = SolverComparison([LUSolver(), stub, refused]).run(problem)
        self.assertEqual((stub.calls, refused.calls), (1, 0))
        self.assertLess(metrics["CG · phần dư"], 1e-12)
        self.assertIn("7 vòng, chưa hội tụ", details)
        self.assertIn("SD: không phù hợp.", details)
        self.assertNotIn("Nghiệm X · SD", parts)

    def test_h07_failing_iterative_solver_does_not_stop_direct_solvers(self):
        problem, expected = spd_problem()
        failure = errors.NotConvergedError("Bước lặp mất độ chính xác.")
        with patch.object(ConjugateGradientSolver, "solve", side_effect=failure) as solve:
            parts, _, details = SolverComparison(
                [ConjugateGradientSolver(), LUSolver(), QRSolver()]).run(problem)
        solve.assert_called_once_with(problem)
        self.assertEqual(set(parts), {"Nghiệm X · LU", "Nghiệm X · QR"})
        self.assertIn("CG: Bước lặp mất độ chính xác.", details)
        np.testing.assert_allclose(parts["Nghiệm X · QR"], expected, atol=1e-12)

    # Lab side, with the calculator's algorithms replaced.
    def test_h08_iterative_refusal_with_mocked_cholesky(self):
        solver = ConjugateGradientSolver()
        with patch("solver_contract.cholesky_lower") as factor:
            self.assertIsNone(solver.refusal(LinearProblem(np.eye(3), np.ones((3, 1)))))
            factor.side_effect = errors.NotPositiveDefiniteError("không xác định dương")
            self.assertIn("xác định dương", solver.refusal(LinearProblem(np.eye(3), np.ones((3, 1)))))
        self.assertEqual(factor.call_count, 2)

    def test_h09_iterative_solvers_against_stub_direct_solver(self):
        problem, expected = spd_problem()
        stub = StubSolver("LU", expected)
        parts, _, _ = SolverComparison([stub, ConjugateGradientSolver(), SteepestDescentSolver()]).run(problem)
        for name in ("CG", "SD"):
            np.testing.assert_allclose(parts[f"Nghiệm X · {name}"], parts["Nghiệm X · LU"], atol=1e-8)

    def test_h10_indefinite_matrix_is_refused_only_by_iterative_solvers(self):
        problem = LinearProblem(np.array([[1., 2], [2, 1]]), np.array([[3.], [3]]))
        for cls in ALL_SOLVERS:
            self.assertEqual(cls().refusal(problem) is None, cls in (LUSolver, QRSolver), cls.name)

    def test_h11_zero_right_side_and_step_limit(self):
        problem = LinearProblem(np.array([[4., 1], [1, 3]]), np.zeros((2, 1)))
        for cls in ALL_SOLVERS:
            report = cls().solve(problem)
            np.testing.assert_array_equal(report.solution, 0)
            self.assertIn(report.steps, (None, 0))
        problem, _ = spd_problem()
        for limit, converged in ((1, False), (1000, True)):
            report = ConjugateGradientSolver(limit=limit).solve(problem)
            self.assertEqual(report.converged, converged)
            self.assertLessEqual(report.steps, limit)
        for bad in (dict(limit=0), dict(tolerance=0), dict(tolerance=float("nan"))):
            with self.assertRaises(ValueError):
                ConjugateGradientSolver(**bad)

    def test_h12_problem_and_runner_reject_invalid_arguments(self):
        for a, b in ((np.ones((2, 3)), np.ones((2, 1))), (np.eye(2), np.ones((3, 1))), (np.eye(2), None)):
            with self.assertRaises(ValueError):
                LinearProblem(a, b)
        source = np.eye(2)
        problem = LinearProblem(source, np.ones((2, 1)))
        source[0, 0] = 99
        self.assertEqual(problem.a[0, 0], 1)
        with self.assertRaises(ValueError):
            problem.a[0, 0] = 5
        for solvers in ([], [LUSolver(), LUSolver()]):
            with self.assertRaises(ValueError):
                SolverComparison(solvers)

    def test_h13_direct_solvers_refuse_a_singular_matrix(self):
        problem = LinearProblem(np.array([[1., 2], [2, 4]]), np.array([[1.], [2]]))
        for cls in (LUSolver, QRSolver):
            with self.subTest(cls.name), self.assertRaises(errors.SingularSystemError):
                cls().solve(problem)


def calculate(op, a, b=None):
    payload = dict(op=op, a=dict(name="A", source=a, sparse=False))
    if b is not None:
        payload["b"] = dict(name="B", source=b, sparse=False)
    return json.loads(respond(json.dumps(dict(action="calculate", payload=payload))))


def lab_session(diagonal=4, off=-1, size=3):
    """A session produced by the real lab code."""
    script = ("const{TridiagonalSystem}=require(process.argv[1]);process.stdout.write(JSON.stringify("
              "new TridiagonalSystem(JSON.parse(process.argv[2]),42).desktopSession()))")
    preset = json.dumps(dict(size=size, diagonal=diagonal, off=off, solution="random"))
    run = subprocess.run(["node", "-e", script, str(LAB/"solver.js"), preset],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def open_in_web(session):
    return json.loads(respond(json.dumps(dict(action="project", payload=session))))


def open_in_desktop(session):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/"phien.matrixlab"
        path.write_text(json.dumps(session), encoding="utf-8")
        return MatrixFileService.load_session(path)


class ErrorContractTests(unittest.TestCase):
    def test_e01_three_platforms_share_one_code_table(self):
        source = (LAB/"solver.js").read_text(encoding="utf-8")
        table = source[source.index("const ERROR_CODES"):source.index("function errorRecord")]
        lab = {code: (kind, flag == "true")
               for code, kind, flag in re.findall(r"(\w+):\['(\w+)',(true|false)\]", table)}
        self.assertEqual(lab, errors.ERROR_CODES)
        self.assertEqual(core.ERROR_CODES, errors.ERROR_CODES)

    def test_e02_bridge_reports_the_shared_record(self):
        for request, code in (((("Giải AX = B"), "1 2\n2 4", "1\n2"), "SINGULAR_SYSTEM"),
                              (("Cholesky", "1 2\n2 1"), "NOT_POSITIVE_DEFINITE"),
                              (("A × B", "1 2", "1 2"), "INVALID_INPUT"),
                              (("A × B", "1e200", "1e200"), "OUT_OF_RANGE")):
            with self.subTest(code=code):
                reply = calculate(*request)
                self.assertFalse(reply["ok"])
                self.assertEqual(set(reply["error"]),
                                 {"code", "kind", "source", "recoverable", "message", "data"})
                self.assertEqual(reply["error"]["code"], code)
        self.assertTrue(calculate("LU", "1 2\n3 4")["ok"])

    def test_e03_unexpected_failure_is_not_hidden(self):
        with patch("bridge.dispatch", side_effect=RuntimeError("hỏng")):
            record = json.loads(respond("{}"))["error"]
        self.assertEqual((record["code"], record["recoverable"]), ("INTERNAL", False))
        self.assertIn("RuntimeError", record["message"])

    @unittest.skipUnless(shutil.which("node"), "needs Node.js to run the lab")
    def test_e04_damaged_lab_session_is_refused_with_the_same_code(self):
        damages = {
            "version": lambda s: s.update(version=2),
            "missing B": lambda s: s["matrices"].pop("B"),
            "row outside A": lambda s: s["matrices"]["A"]["row"].__setitem__(0, 99),
            "text in B": lambda s: s["matrices"]["B"]["real"].__setitem__(0, ["x"]),
        }
        open_in_desktop(lab_session())
        self.assertTrue(open_in_web(lab_session())["ok"])
        for name, damage in damages.items():
            session = lab_session()
            damage(session)
            with self.subTest(name):
                self.assertEqual(open_in_web(session)["error"]["code"], "INVALID_FILE")
                with self.assertRaises(core.MatrixError) as caught:
                    open_in_desktop(session)
                self.assertEqual(core.error_record(caught.exception)["code"], "INVALID_FILE")

    @unittest.skipUnless(shutil.which("node"), "needs Node.js to run the lab")
    def test_e05_singular_lab_session_is_refused_with_the_same_code(self):
        session = lab_session()
        a = session["matrices"]["A"]
        a["real"] = [0 if row == 1 else value for row, value in zip(a["row"], a["real"])]
        opened = open_in_web(session)["result"]
        records = {m["name"]: m for m in opened["matrices"]}
        payload = dict(op="Giải AX = B", a=records["A"], b=records["B"])
        reply = json.loads(respond(json.dumps(dict(action="calculate", payload=payload))))
        self.assertEqual(reply["error"]["code"], "SINGULAR_SYSTEM")
        matrices, _ = open_in_desktop(session)
        with self.assertRaises(core.MatrixError) as caught:
            core.OPERATIONS["Giải hệ AX = B"].execute(matrices["A"], matrices["B"])
        self.assertEqual(core.error_record(caught.exception)["code"], "SINGULAR_SYSTEM")


class SparseProbeTests(unittest.TestCase):
    def test_s01_probe_estimates_the_true_residual(self):
        """Regression: dividing by ‖Z‖F understated the residual by sqrt(n)."""
        for n in (64, 256, 1024):
            a = sparse.diags([-np.ones(n-1), 4*np.ones(n), -np.ones(n-1)], [-1, 0, 1], format="csr")
            error = sparse.random(n, n, density=5/n, random_state=n, format="csr") * 1e-6
            true = sparse.linalg.norm(error)/sparse.linalg.norm(a)
            estimate = _factor_probes(a, sparse.eye(n, format="csr"), a - error)
            with self.subTest(n=n):
                self.assertAlmostEqual(estimate/true, 1, delta=0.35)

    def test_s02_probe_vectors_are_reproducible_signs(self):
        z = _probe_vectors(50)
        self.assertEqual(z.shape, (50, PROBES))
        self.assertEqual(set(np.unique(z)), {-1.0, 1.0})
        np.testing.assert_array_equal(z, _probe_vectors(50))


if __name__ == "__main__":
    unittest.main()
