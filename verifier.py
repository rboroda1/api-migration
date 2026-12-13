"""Finite-test behavior comparison. This is not formal semantic verification."""
import math


def equivalent(left, right, rtol=1e-7, atol=1e-9):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(left, right, rel_tol=rtol, abs_tol=atol)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(equivalent(a, b, rtol, atol) for a, b in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(equivalent(left[k], right[k], rtol, atol) for k in left)
    return type(left) is type(right) and left == right


def verify(reference, candidate, comparison):
    if not reference.ok:
        return {"execution_success": candidate.ok, "behavioral_success": False, "failure": "reference_failed"}
    if not candidate.ok:
        return {"execution_success": False, "behavioral_success": False, "failure": candidate.failure}
    passed = equivalent(reference.outputs, candidate.outputs, comparison["relative_tolerance"], comparison["absolute_tolerance"])
    return {"execution_success": True, "behavioral_success": passed,
            "failure": "" if passed else "behavioral_mismatch"}
