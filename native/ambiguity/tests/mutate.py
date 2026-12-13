"""Run real edits of the production record logic in separate host-only builds."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import tempfile

BASE = Path(__file__).resolve().parents[1]
MUTANTS = {
    "drop_effect": ("value->count + 1", "value->count"),
    "omit_receipt_from_commit": ("use_receipts ? op_id : 0", "0"),
    "reverse_duplicate_match": ("value->receipt_id == op_id", "value->receipt_id != op_id"),
    "ignore_stored_duplicate": ("if (*deduplicated) return 0;", "if (*deduplicated) *deduplicated = 0;"),
    "assume_empty_record": ("*value = (struct record){count, id};", "*value = (struct record){0, 0};"),
    "accept_trailing_bytes": ("(size_t)len == n", "(size_t)len <= n"),
    "omit_data_fsync": (" || fsync(fileno(out)) != 0", ""),
}


def disable_core():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def evaluate():
    source = (BASE / "record.c").read_text()
    test = BASE / "tests/record_test.c"
    rows = []
    for name, mutation in [("original", None), *MUTANTS.items()]:
        code = source
        if mutation:
            old, new = mutation
            if code.count(old) != 1:
                raise ValueError(f"{name}: stale mutation")
            code = code.replace(old, new)
        with tempfile.TemporaryDirectory(prefix="continuum-counter-mutant-") as tmp:
            path = Path(tmp)
            (path / "record.c").write_text(code)
            compilation = subprocess.run(["cc", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-Wall",
                "-Wextra", "-Werror", "-I", str(BASE), str(test), "record.c", "-o", "test"],
                cwd=path, capture_output=True)
            if compilation.returncode:
                raise ValueError(f"{name}: compilation failed: {compilation.stderr.decode()}")
            result = subprocess.run(["./test"], cwd=path, capture_output=True, timeout=5,
                                    preexec_fn=disable_core)
            if name == "original" and result.returncode:
                raise ValueError("unmodified record implementation failed regression")
            rows.append({"version": name, "source_sha256": hashlib.sha256(code.encode()).hexdigest(),
                         "test_returncode": result.returncode,
                         "assessment": ("baseline_pass" if not mutation else
                                        "detected" if result.returncode else "survived")})
    return {"scope": "POSIX host, original C persistence functions, private source copies",
            "test_sha256": hashlib.sha256(test.read_bytes()).hexdigest(), "results": rows,
            "limitation": "Omitting fsync can survive a functional test with a running filesystem. "
                          "This experiment does not measure physical persistence or power loss."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    report = json.dumps(evaluate(), indent=2) + "\n"
    if args.output:
        with args.output.open("x") as out:
            out.write(report)
    print(report, end="")
