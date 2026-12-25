"""Import guard: makes Spot, BuDDy and every upstream module unimportable in the independent path."""
import sys

FORBIDDEN = {"spot", "buddy", "_buddy", "ltl", "ltl_equiv", "check_candidates", "verifier_transport", "benchmark",
             "hard_benchmark", "rekey", "create", "finetune", "openai", "anthropic", "requests", "httpx", "tinker"}


class _Blocker:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in FORBIDDEN:
            raise ImportError(f"RLT-AMB-001A isolation: import of {name!r} is forbidden in the independent path")
        return None


def enforce():
    loaded = sorted(m for m in sys.modules if m.split(".")[0] in FORBIDDEN)
    if loaded:
        raise RuntimeError(f"isolation violated, already loaded: {loaded}")
    if not any(isinstance(f, _Blocker) for f in sys.meta_path):
        sys.meta_path.insert(0, _Blocker())


def assert_clean():
    loaded = sorted(m for m in sys.modules if m.split(".")[0] in FORBIDDEN)
    if loaded:
        raise RuntimeError(f"isolation violated: {loaded}")
