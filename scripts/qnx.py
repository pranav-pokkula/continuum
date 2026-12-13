#!/usr/bin/env python3
"""Operate only the configured build container and project-owned snapshot target."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess as sp
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOCAL = ROOT / ".continuum"
ARTIFACTS = ["continuum-runner", "sensor-v1", "sensor-v2", "controller-v1",
             "controller-v2", "config-v1", "config-v2"]
DEFAULT = {"profile": "qnx", "context": "colima-qnx", "container": "qnx-build",
           "image_dir": "~/qnx-local/sdk/images/qemu/qemu/output",
           "sdk": "/home/developer/qnx800", "workspace": "/home/developer/work/continuum",
           "ssh_user": "qnxuser", "ssh_port": 2222}
CFG = DEFAULT.copy()


def load():
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    config = LOCAL / "config.json"
    if config.exists():
        settings = json.loads(config.read_text())
        if not isinstance(settings, dict) or set(settings) - set(CFG):
            raise ValueError("unknown local configuration keys")
        CFG.update(settings)
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", CFG["ssh_user"]):
        raise ValueError("invalid SSH user")
    if type(CFG["ssh_port"]) is not int or not 1 <= CFG["ssh_port"] <= 65535:
        raise ValueError("invalid SSH port")


def command(argv, **kwargs):
    return sp.run(list(map(str, argv)), check=True, **kwargs)


def ssh_args():
    known = LOCAL / "verified_hosts"
    pin = ["-o", "UserKnownHostsFile=" + str(known)] if known.exists() else []
    return ["ssh", *pin, "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3",
            "-S", str(LOCAL / "ssh.sock"), "-p", str(CFG["ssh_port"]),
            CFG["ssh_user"] + "@127.0.0.1"]


def remote(script, **kwargs):
    return command([*ssh_args(), script], **kwargs)


def identity():
    result = remote("uname -s && uname -r && uname -p", capture_output=True, text=True, timeout=12)
    parts = result.stdout.split()
    if len(parts) != 3 or parts[0] != "QNX" or not re.fullmatch(r"8[.][0-9.]+", parts[1]) or parts[2] != "x86_64":
        raise ValueError("target identity differs from QNX 8 x86_64: " + repr(parts))
    return " ".join(parts)


def docker(*args, **kwargs):
    return command(["docker", "--context", CFG["context"], *args], **kwargs)


def build():
    args = ["exec", CFG["container"], "bash", "-ec"]
    script = ('source "$1/qnxsdp-env.sh" >/dev/null; cd "$2"; '
              'qcc -V 2>&1 | tee build/qcc.txt; '
              'make -B -C native -j1; qcc -Vgcc_ntox86_64 -Wall -Wextra '
              '-o build/phase-zero-probe scripts/probe.c')
    (ROOT / "build").mkdir(exist_ok=True)
    docker(*args, script, "build", CFG["sdk"], CFG["workspace"])
    binary = ROOT / "build/native"
    hashes = {name: sha(binary / name) for name in ARTIFACTS}
    versions = (ROOT / "build/qcc.txt").read_text()
    compiler = re.search(r"([\d.]+),gcc_ntox86_64\b", versions)
    if compiler is None:
        raise ValueError("qcc did not advertise an x86-64 variant")
    spec = {"compiler": "QNX qcc GCC " + compiler[1] + " gcc_ntox86_64",
            "binary_sha256": hashes, "native_source_sha256": sources(),
            "command": "make -B -C native -j1"}
    (binary / "build.json").write_text(json.dumps(spec, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / "native").rglob("*"))
            if "ambiguity" not in p.relative_to(ROOT / "native").parts
            and p.is_file() and (p.suffix in {".h", ".c"} or p.name == "Makefile")}


def boot():
    image = Path(CFG["image_dir"]).expanduser()
    for f in ["ifs.bin", "disk-qemu.vmdk", "disk-qemu"]:
        if not (image / f).is_file():
            raise ValueError("missing existing QEMU input: " + f)
    if (LOCAL / "monitor.sock").exists():
        raise ValueError("QEMU monitor socket already exists; check target status")
    command(["qemu-system-x86_64", "-snapshot", "-cpu", "max", "-smp", "2", "-m", "3G",
             "-accel", "tcg,thread=multi", "-kernel", image / "ifs.bin",
             "-drive", "file=" + str(image / "disk-qemu.vmdk") + ",format=vmdk,if=ide",
             "-netdev", f"user,id=net0,hostfwd=tcp:127.0.0.1:{CFG['ssh_port']}-:22",
             "-device", "virtio-net-pci,netdev=net0", "-device", "virtio-rng-pci",
             "-display", "none", "-vga", "none", "-chardev",
             "socket,id=console,path=" + str(LOCAL / "console.sock") + ",server=on,wait=off",
             "-serial", "chardev:console",
             "-monitor", "unix:" + str(LOCAL / "monitor.sock") + ",server=on,wait=off",
             "-pidfile", LOCAL / "qemu.pid", "-daemonize"])


def stop_target():
    monitor = LOCAL / "monitor.sock"
    with contextlib.suppress(sp.SubprocessError):
        remote("sync", capture_output=True, timeout=10)
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        client.connect(str(monitor))
        client.sendall(b"quit\n")
        while client.recv(4096):
            pass


def doctor():
    status = {"build_ready": False, "target_ready": False, "detail": ""}
    try:
        info = docker("inspect", "--format", "{{.State.Running}}", CFG["container"],
                      capture_output=True, text=True, timeout=5)
        status["build_ready"] = info.stdout.strip() == "true"
    except (OSError, sp.SubprocessError):
        pass
    try:
        status["target"] = identity()
        status["target_ready"] = True
    except (ValueError, OSError, sp.SubprocessError) as exc:
        message = getattr(exc, "stderr", "") or str(exc)
        if "Host key verification failed" in message:
            message = "Guest SSH host key requires owner verification in the local serial console."
        elif "Permission denied" in message:
            message = "Owner SSH authentication is required."
        elif "Connection refused" in message:
            message = "The loopback SSH endpoint is stopped or still booting."
        status["detail"] = message
    status["artifacts_ready"] = all((ROOT / "build/native" / n).is_file() for n in [*ARTIFACTS,"build.json"])
    return status


def wait():
    last = "target unavailable"
    for _ in range(48):
        try:
            print(identity())
            return
        except sp.CalledProcessError as exc:
            last = exc.stderr.strip()
            if "Permission denied" in last or "Host key verification failed" in last:
                break
        except sp.TimeoutExpired:
            last = "SSH handshake timed out"
        time.sleep(2)
    raise ValueError(last)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    for name in ("start-build", "stop-build", "build", "start-target", "stop-target", "wait", "probe"):
        sub.add_parser(name)
    sub.add_parser("doctor").add_argument("--json", action="store_true")
    sub.add_parser("run").add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    load()
    if args.op == "start-build":
        command(["colima", "start", "--profile", CFG["profile"], "--activate=false"])
        docker("start", CFG["container"])
    elif args.op == "stop-build":
        command(["colima", "stop", "--profile", CFG["profile"]])
    elif args.op == "doctor":
        print(json.dumps(doctor(), indent=2))
    elif args.op == "build":
        build()
    elif args.op == "start-target":
        boot()
    elif args.op == "wait":
        wait()
    elif args.op == "stop-target":
        with run_lock():
            stop_target()
    elif args.op == "run":
        with run_lock():
            experiment(args.output)
    elif args.op == "probe":
        with run_lock():
            probe()


@contextlib.contextmanager
def run_lock():
    with (LOCAL / "run.lock").open("a") as file:
        try:
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("another target operation is active") from exc
        yield


@contextlib.contextmanager
def guest_dir():
    folder = "/tmp/continuum-" + uuid.uuid4().hex
    remote("umask 077 && mkdir " + folder, timeout=15)
    try:
        yield folder
    finally:
        # Never remove an active runner's directory. The guest shell clears 'active'
        # after wait/atexit; loss of transport leaves only a disposable snapshot.
        remote("if test -d " + folder + "/active; then touch " + folder
               + "/cancel; fi; i=0; while test -d " + folder
               + '/active && test "$i" -lt 15; do sleep 1; i=$((i+1)); done; '
               + "test ! -d " + folder + "/active && rm -rf " + folder, timeout=25)


def upload(path, dest):
    expected = sha(path)
    with path.open("rb") as binary:
        remote("umask 077 && cat > " + dest + " && chmod 700 " + dest, stdin=binary, timeout=60)
    # Read back over authenticated transport. Works on guests without sha256sum.
    data = remote("cat " + dest, capture_output=True, timeout=60).stdout
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("deployed artifact mismatch: " + path.name)


def probe():
    print(identity(), flush=True)
    with guest_dir() as d:
        upload(ROOT / "build/phase-zero-probe", d + "/probe")
        remote(d + "/probe", timeout=20)


def experiment(destination):
    from engine.evidence import seal_bundle
    from engine.scenario import digest, load as load_scenario

    from engine.native_adapter import require_supported
    scenario = load_scenario(ROOT / "scenarios/examples/industrial.json")
    require_supported(scenario)
    folder = Path(destination)
    folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    ident = "run-" + uuid.uuid4().hex
    meta = {"format": 1, "id": ident, "scenario": scenario["id"],
            "scenario_sha256": digest(scenario), "classification": "unavailable",
            "environment": {"suite": "all", "adapter": "scripts/qnx.py", "snapshot": True},
            "binary_sha256": {}, "complete": False,
            "reproduce": "python3 scripts/qnx.py run --output .continuum/runs/new-attempt"}
    raw = folder / "runner.stdout"
    raw.touch()
    events = folder / "events.jsonl"
    events.touch()

    def cancel(signum, frame):
        raise InterruptedError("native run cancelled")

    previous = signal.signal(signal.SIGTERM, cancel)
    try:
        print("Checking the QNX target and build identities", file=sys.stderr, flush=True)
        target = identity()
        directory = ROOT / "build/native"
        spec = json.loads((directory / "build.json").read_text())
        actual = {name: sha(directory / name) for name in ARTIFACTS}
        if actual != spec["binary_sha256"] or sources() != spec["native_source_sha256"]:
            raise ValueError("native source or artifact changed since build; rebuild before deployment")
        meta["binary_sha256"] = actual
        meta["environment"].update(target=target, compiler=spec["compiler"])
        (folder / "build.json").write_text(json.dumps(spec, indent=2) + "\n")
        with guest_dir() as d:
            print("Deploying seven executables and checking each readback", file=sys.stderr, flush=True)
            for name in ARTIFACTS:
                upload(directory / name, d + "/" + name)
            meta["classification"] = "actual_native_qnx"
            print("Running the matrix, migration, rollback and recovery checks", file=sys.stderr, flush=True)
            with raw.open("wb") as stdout, (folder / "runner.stderr").open("wb") as stderr:
                result = remote("cd " + d + " && mkdir active && mkfifo stream || exit 2; "
                                "./continuum-runner all >stream & child=$!; trap '' PIPE; "
                                "while IFS= read -r row; do test -f cancel && break; "
                                "printf '%s\\n' \"$row\" || break; done <stream; "
                                'wait "$child"; rc=$?; rmdir active; exit $rc',
                                stdout=stdout, stderr=stderr, timeout=240)
                meta["environment"]["runner_exit"] = result.returncode
        if raw.stat().st_size == 0:
            raise ValueError("runner returned no observations")
        command([sys.executable, ROOT / "native/tests/verify_run.py", raw], stdout=sys.stderr)
        meta["complete"] = True
    except (OSError, ValueError, sp.SubprocessError, KeyboardInterrupt) as error:
        if isinstance(error, sp.CalledProcessError):
            meta["environment"]["exit_status"] = error.returncode
        (folder / "error.txt").write_text((getattr(error, "stderr", None) or str(error)) + "\n")
        raise
    finally:
        signal.signal(signal.SIGTERM, previous)
        # Incomplete transfers retain all raw bytes. Only whole valid events enter the index.
        with events.open("wb") as out:
            for line in raw.read_bytes().splitlines():
                try:
                    event = json.loads(line)
                    if (not isinstance(event, dict) or not isinstance(event.get("check"), str)
                            or event.get("verdict") not in {"PASS", "FAIL", "UNKNOWN"}
                            or not isinstance(event.get("observed"), str)):
                        raise ValueError("invalid measurement")
                    out.write(line + b"\n")
                except (ValueError, UnicodeDecodeError):
                    meta["complete"] = False
        (folder / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
        seal_bundle(folder)
    if not meta["complete"]:
        raise ValueError("incomplete runner output; inspect the sealed bundle")
    print(str(folder))


if __name__ == "__main__":
    try:
        main()
    except (OSError, sp.SubprocessError, ValueError) as error:
        print(getattr(error, "stderr", "") or str(error), file=sys.stderr)
        sys.exit(2)
