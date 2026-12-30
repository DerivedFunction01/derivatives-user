"""Gate leg for the mining loop engine's own controls."""
import importlib
import sys


def check_querytree() -> list[str]:
    """Run the querytree tests and the fixed-seed leg; return failures."""
    problems = []
    modules = []
    for mod_name in ("classifier.tests.test_querytree",
                     "classifier.tests.test_querytree_optimizer",
                     "classifier.tests.test_querytree_store",
                     "classifier.tests.test_querytree_genext"):
        try:
            modules.append(importlib.import_module(mod_name))
        except Exception as exc:
            return [f"test module does not import: {exc}"]
    for module in modules:
        for name in sorted(dir(module)):
            if not name.startswith("test_"):
                continue
            try:
                getattr(module, name)()
            except Exception as exc:
                problems.append(f"{name}: {exc}")
    import pathlib

    from classifier.querytree import inputs_check

    pkg = pathlib.Path(__file__).with_name("querytree")
    problems.extend(inputs_check.check_inputs(pkg)["problems"])
    problems.extend(inputs_check.scan_word_lists(pkg))
    return problems


if __name__ == "__main__":
    sys.exit(1 if check_querytree() else 0)
