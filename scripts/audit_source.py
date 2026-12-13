#!/usr/bin/env python3
"""Review files actually selected for Git. Print findings by path without matching bytes."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_DIRS = {".continuum", ".venv", "node_modules", ".aws", ".qnx", ".ssh", ".colima"}
FORBIDDEN_SUFFIXES = {".pem", ".key", ".vmdk", ".qcow2", ".ifs", ".o", ".so", ".dylib", ".sqlite", ".db", ".mp4"}
SIGNATURES = [re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"),
              re.compile(rb"\bAKIA[A-Z0-9]{16}\b"), re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b")]
BINARY_MAGIC = (b"\x7fELF", bytes.fromhex("cffaedfe"), bytes.fromhex("feedfacf"), b"SQLite format 3\x00")


def main():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().strip("\0").split("\0")
    findings = []
    for rel in paths:
        path = ROOT / rel
        if not path.exists() or path.is_symlink():
            findings.append((rel, "missing file or symbolic link"))
            continue
        blob = path.read_bytes()
        if (PRIVATE_DIRS.intersection(Path(rel).parts) or path.suffix in FORBIDDEN_SUFFIXES
                or path.name.startswith(".env") and path.name != ".env.example"):
            findings.append((rel, "restricted path or extension"))
        if blob.startswith(BINARY_MAGIC) or any(p.search(blob) for p in SIGNATURES):
            findings.append((rel, "binary or credential-shaped material"))
        if str(Path.home()).encode() in blob:
            findings.append((rel, "machine-specific absolute home path"))
    for rel, reason in findings:
        print(f"{rel}: {reason}")
    print(f"{len(paths)} tracked paths examined; {len(findings)} flagged findings.")
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
