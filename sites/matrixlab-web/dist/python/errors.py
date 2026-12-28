"""Error contract shared by web Python, the JavaScript lab and the desktop app.

Every platform reports a failure as the same six fields, so a caller can react to
the code without knowing which language raised it.
"""
import numpy as np

# code: (kind, whether the user can fix the input and try again)
ERROR_CODES = {
    "INVALID_INPUT": ("input", True),
    "INVALID_FILE": ("input", True),
    "SINGULAR_SYSTEM": ("numeric", True),
    "NOT_POSITIVE_DEFINITE": ("numeric", True),
    "NOT_CONVERGED": ("numeric", True),
    "OUT_OF_RANGE": ("numeric", True),
    "BUDGET_EXCEEDED": ("resource", True),
    "INTERNAL": ("internal", False),
}


class MatrixLabError(ValueError):
    """Base class. It stays a ValueError so existing handlers keep working."""
    code = "INVALID_INPUT"

    def __init__(self, message, **data):
        super().__init__(message)
        self.data = data


class InvalidFileError(MatrixLabError):
    code = "INVALID_FILE"


class SingularSystemError(MatrixLabError):
    code = "SINGULAR_SYSTEM"


class NotPositiveDefiniteError(MatrixLabError):
    code = "NOT_POSITIVE_DEFINITE"


class NotConvergedError(MatrixLabError):
    code = "NOT_CONVERGED"


class OutOfRangeError(MatrixLabError):
    code = "OUT_OF_RANGE"


class BudgetExceededError(MatrixLabError):
    code = "BUDGET_EXCEEDED"


def error_code(error):
    if isinstance(error, MatrixLabError):
        return error.code
    if isinstance(error, (FloatingPointError, OverflowError)):
        return "OUT_OF_RANGE"
    if isinstance(error, np.linalg.LinAlgError):
        return "SINGULAR_SYSTEM"
    if isinstance(error, (ValueError, TypeError, KeyError)):
        return "INVALID_INPUT"
    return "INTERNAL"


def error_record(error, source="web-python"):
    code = error_code(error)
    kind, recoverable = ERROR_CODES[code]
    plain = isinstance(error, (ValueError, TypeError, OSError))
    return {"code": code, "kind": kind, "source": source, "recoverable": recoverable,
            "message": str(error) if plain else f"{type(error).__name__}: {error}",
            "data": getattr(error, "data", {})}
