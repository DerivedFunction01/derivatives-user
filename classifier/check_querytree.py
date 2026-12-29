"""Gate leg for the mining loop engine's own controls."""
import importlib
import sys


def check_querytree() -> list[str]:
    """Run the querytree test module; return its failures."""
    problems = []
    try:
        module = importlib.import_module("classifier.tests.test_querytree")
    except Exception as exc:
        return [f"test module does not import: {exc}"]
    for name in sorted(dir(module)):
        if not name.startswith("test_"):
            continue
        try:
            getattr(module, name)()
        except Exception as exc:
            problems.append(f"{name}: {exc}")
    return problems


if __name__ == "__main__":
    sys.exit(1 if check_querytree() else 0)
