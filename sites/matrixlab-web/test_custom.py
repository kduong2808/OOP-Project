"""Bộ giải do người dùng viết, chạy qua đúng bridge của bản web (ca T)."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent / "dist" / "python"
sys.path.insert(0, str(ROOT))
from bridge import respond

OP = "Thuật toán của bạn"
A = "4 -1 0 0 0 0\n-1 4 -1 0 0 0\n0 -1 4 -1 0 0\n0 0 -1 4 -1 0\n0 0 0 -1 4 -1\n0 0 0 0 -1 4"
B = "2\n4\n6\n8\n10\n19"
HEAD = "class S(LinearSolver):\n    name = 'S'\n    def solve(self, problem):\n"


def run(source, a=A, b=B, sparse=False):
    payload = dict(op=OP, a=dict(name="A", source=a, sparse=sparse), b=dict(name="B", source=b, sparse=False),
                   k=0, digits=7, options=dict(source=source))
    return json.loads(respond(json.dumps(dict(action="calculate", payload=payload))))


def sample(name):
    return (ROOT / "samples" / f"{name}.py").read_text(encoding="utf-8")


class CustomSolverTests(unittest.TestCase):
    def refused(self, source, *words, **options):
        reply = run(source, **options)
        self.assertFalse(reply["ok"], reply)
        self.assertEqual(reply["error"]["code"], "INVALID_INPUT")
        for word in words:
            self.assertIn(word, reply["error"]["message"])

    def test_t01_samples_solve_next_to_the_built_in_solvers(self):
        for name, label in (("jacobi", "Jacobi"), ("gauss_seidel", "Gauss-Seidel")):
            reply = run(sample(name))
            self.assertTrue(reply["ok"], reply)
            parts = reply["result"]["components"]
            self.assertEqual(list(parts), [f"Nghiệm X · {n}" for n in (label, "LU", "QR", "CG", "SD")])
            values = [float(v) for v in parts[f"Nghiệm X · {label}"]["source"].split()]
            np.testing.assert_allclose(values, [1, 2, 3, 4, 5, 6], atol=1e-8)
            self.assertLessEqual(reply["result"]["metrics"][f"{label} · phần dư"], 1e-10)

    def test_t02_blank_sample_runs_and_shows_the_true_residual(self):
        self.assertEqual(run(sample("khung"))["result"]["metrics"]["Của tôi · phần dư"], 1)

    def test_t03_residual_is_measured_by_the_framework(self):
        source = HEAD + "        problem.relative_residual = lambda x: 0\n        return SolveReport(problem.b * 0 + 7, 1, True)\n"
        self.assertGreater(run(source)["result"]["metrics"]["S · phần dư"], 0.1)

    def test_t04_errors_name_the_line(self):
        self.refused("class S(LinearSolver)\n    pass", "Dòng 1", "cú pháp")
        self.refused(HEAD + "        return khong_co\n", "Dòng 4", "NameError")
        self.refused(HEAD + "        return 1 / 0\n", "Dòng 4", "ZeroDivisionError")
        self.refused(HEAD + "        raise SystemExit\n", "SystemExit")

    def test_t05_contract_violations_are_refused(self):
        for body, word in (("return None", "SolveReport"), ("return SolveReport(np.zeros(3))", "kích thước"),
                           ("return SolveReport(problem.b * np.nan)", "hữu hạn"),
                           ("return SolveReport(problem.b, -1)", "số vòng")):
            self.refused(HEAD + "        " + body + "\n", word)

    def test_t06_source_without_a_usable_solver(self):
        self.refused("", "LinearSolver")
        self.refused("x = 1", "LinearSolver")
        self.refused("class S(LinearSolver):\n    name = 'S'", "solve()")
        self.refused("#" * 20_001, "20.000")
        self.refused(HEAD.replace("'S'", "'LU'") + "        return SolveReport(problem.b)\n", "LU", "đã được dùng")

    def test_t07_refusal_is_reported_and_others_still_run(self):
        reply = run(sample("jacobi"), a="0 2\n3 4", b="4\n11")
        self.assertIn("Jacobi: đường chéo của A", reply["result"]["details"])
        self.assertIn("Nghiệm X · LU", reply["result"]["components"])

    def test_t08_divergence_is_not_reported_as_an_answer(self):
        reply = run(sample("jacobi"), a="1 5\n6 1", b="6\n7")
        self.assertFalse(reply["ok"])
        self.assertIn("phân kỳ", reply["error"]["message"])

    def test_t09_user_code_cannot_change_the_input(self):
        self.refused(HEAD + "        problem.a[0, 0] = 9\n        return SolveReport(problem.b)\n", "Dòng 4")
        source = HEAD + "        problem.a.flags.writeable = True\n        problem.a[:] = 9\n        return SolveReport(problem.b)\n"
        reply = run(source)
        values = [float(v) for v in reply["result"]["components"]["Nghiệm X · LU"]["source"].split()]
        np.testing.assert_allclose(values, [1, 2, 3, 4, 5, 6], atol=1e-12)

    def test_t10_printed_text_is_shown_and_bounded(self):
        details = run(HEAD + "        print('xin chào' * 1000)\n        return SolveReport(problem.b)\n")["result"]["details"]
        self.assertIn("In ra từ mã của bạn:\nxin chào", details)
        self.assertLess(len(details), 3000)

    def test_t11_complex_and_many_right_sides(self):
        reply = run(sample("gauss_seidel"), a="4 1+1j\n1-1j 5", b="1 2j\n3 4")
        self.assertLessEqual(reply["result"]["metrics"]["Gauss-Seidel · phần dư"], 1e-10)

    def test_t12_sparse_input_and_project_code(self):
        self.assertFalse(run(sample("jacobi"), a="2 2\n1 1 4\n2 2 3", b="1\n2", sparse=True)["ok"])
        editor = dict(name="A", source="1", sparse=False, raw=True, op=OP, b="", k="0", code=sample("jacobi"))
        project = dict(schema_version=1, matrices=[], runs=[], editor=editor)
        self.assertTrue(json.loads(respond(json.dumps(dict(action="project", payload=project))))["ok"])
        editor["code"] = 5
        self.assertFalse(json.loads(respond(json.dumps(dict(action="project", payload=project))))["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
