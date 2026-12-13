"""Flat, size-limited evidence bundles. Integrity is relative to the supplied manifest."""
import hashlib
import os
import re
import stat
from pathlib import Path
from .scenario import canonical, fields, identifier, parse_json, require, string

CLASSES = {"actual_native_qnx", "actual_host", "synthetic_fixture", "recorded_native", "unavailable"}
HEX = re.compile(r"[0-9a-f]{64}\Z")
MAX_SIZE = 32 * 1024 * 1024


def _snapshot(folder):
    directory = Path(folder)
    require(directory.is_dir() and not directory.is_symlink(), "bundle: expected an ordinary directory")
    contents = {}
    size = 0
    for path in sorted(directory.iterdir()):
        identifier(path.name, "bundle filename")
        require(path.is_file() and not path.is_symlink(), f"{path.name}: expected regular file")
        require(len(contents) < 64, "bundle: too many files")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            require(stat.S_ISREG(os.fstat(fd).st_mode), f"{path.name}: expected regular file")
            data = stream.read(MAX_SIZE - size + 1)
        size += len(data)
        require(size <= MAX_SIZE, "bundle exceeds 32 MiB")
        contents[path.name] = data
    return contents


def _parse(files):
    require({"metadata.json","events.jsonl"} <= files.keys(), "bundle requires metadata.json and events.jsonl")
    meta = parse_json(files["metadata.json"])
    fields(meta, "format id scenario scenario_sha256 classification environment binary_sha256 complete reproduce", "metadata")
    require(type(meta["format"]) is int and meta["format"] == 1, "unsupported bundle format")
    identifier(meta["id"], "experiment id")
    identifier(meta["scenario"], "experiment scenario")
    require(type(meta["scenario_sha256"]) is str and HEX.fullmatch(meta["scenario_sha256"]), "invalid scenario hash")
    require(type(meta["classification"]) is str and meta["classification"] in CLASSES, "unknown evidence classification")
    require(type(meta["complete"]) is bool, "complete must be boolean")
    require(type(meta["environment"]) is dict, "environment must be an object")
    hashes = meta["binary_sha256"]
    require(type(hashes) is dict, "binary_sha256 must be an object")
    for key, value in hashes.items():
        identifier(key, "artifact")
        require(type(value) is str and HEX.fullmatch(value), f"{key}: invalid artifact hash")
    if meta["classification"] in {"actual_native_qnx", "recorded_native"}:
        for name in ("target", "compiler"):
            string(meta["environment"].get(name), name)
        require(hashes, "native evidence requires binary hashes")
        if meta["complete"]:
            require({"runner.stdout","build.json"} <= files.keys(), "complete native bundle requires raw runner output and build identities")
            require(files["runner.stdout"].splitlines() == files["events.jsonl"].splitlines(), "event index does not match raw native output")
            build = parse_json(files["build.json"])
            require(type(build) is dict and build.get("binary_sha256") == hashes, "native build and metadata binary identities differ")
    string(meta["reproduce"], "reproduce")
    events = []
    for i, line in enumerate(files["events.jsonl"].splitlines(), 1):
        require(len(events) < 100000, "event budget exceeded")
        try:
            event = parse_json(line)
        except ValueError as exc:
            raise ValueError(f"events.jsonl:{i}: {exc}") from exc
        require(type(event) is dict, f"events.jsonl:{i}: object expected")
        if "check" in event:
            identifier(event["check"], "check")
            require(event.get("verdict") in ("PASS","FAIL","UNKNOWN"), f"events.jsonl:{i}: invalid verdict")
            string(event.get("observed"), f"events.jsonl:{i}.observed")
        events.append(event)
    return meta, events


def _hashes(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items() if name != "manifest.json"}


def seal_bundle(folder):
    files = _snapshot(folder)
    require("manifest.json" not in files, "bundle already sealed")
    _parse(files)
    manifest = {"format": 1, "files": _hashes(files)}
    with (Path(folder) / "manifest.json").open("xb") as stream:
        stream.write(canonical(manifest) + b"\n")
    return verify_bundle(folder)


def read_bundle(folder):
    files = _snapshot(folder)
    require("manifest.json" in files, "missing manifest.json")
    manifest = parse_json(files["manifest.json"])
    fields(manifest, "format files", "manifest")
    require(type(manifest["format"]) is int and manifest["format"] == 1, "unsupported manifest")
    require(manifest["files"] == _hashes(files), "SHA-256 manifest mismatch: bundle contents changed")
    return _parse(files)


def verify_bundle(folder):
    return read_bundle(folder)[0]


def read_events(folder):
    return read_bundle(folder)[1]
