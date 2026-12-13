#!/usr/bin/env python3
"""Owner-interactive authentication for a freshly booted, local QEMU snapshot."""
import argparse
import base64
import binascii
import hashlib
import hmac
import os
import select
import socket
import subprocess
import sys
import tempfile
import termios
import tty
from pathlib import Path

if __package__:
    from .qnx import LOCAL, CFG, load
else:
    from qnx import LOCAL, CFG, load


def console():
    print("Sign in on this project-owned serial console and run the command below.")
    print("  ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub")
    print("Copy the public SHA256 fingerprint, run 'exit', then press Control-].", flush=True)
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(str(LOCAL / "console.sock"))
        previous = termios.tcgetattr(0)
        try:
            tty.setraw(0)
            client.sendall(b"\r")
            while True:
                ready, _, _ = select.select([client, sys.stdin], [], [])
                if client in ready:
                    chunk = client.recv(4096)
                    if not chunk:
                        raise RuntimeError("serial console disconnected")
                    os.write(1, chunk)
                if sys.stdin in ready:
                    chunk = os.read(0, 1024)
                    if not chunk or b"\x1d" in chunk:
                        return
                    client.sendall(chunk)
        finally:
            termios.tcsetattr(0, termios.TCSADRAIN, previous)


def fingerprint_bytes(value):
    text = value.strip()
    if text.upper().startswith("SHA256:"):
        text = text[7:]
    try:
        digest = base64.b64decode(text + "=" * (-len(text) % 4), validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Expected a SHA-256 fingerprint copied from the guest console.") from None
    if len(digest) != hashlib.sha256().digest_size:
        raise ValueError("A SHA-256 fingerprint must decode to 32 bytes.")
    return digest


def verified_record(scanned, port, fingerprint):
    wanted = fingerprint_bytes(fingerprint)
    endpoint = "127.0.0.1" if port == 22 else f"[127.0.0.1]:{port}"
    for raw in scanned.splitlines():
        fields = raw.partition("#")[0].split()
        if len(fields) < 3:
            continue
        hosts, kind, encoded = fields[:3]
        if endpoint not in hosts.split(",") or kind != "ssh-ed25519":
            continue
        try:
            blob = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            continue
        # RFC 8709 wire encoding: the algorithm string and a 32-byte public key.
        prefix = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"
        if len(blob) != len(prefix) + 32 or not blob.startswith(prefix):
            continue
        if hmac.compare_digest(hashlib.sha256(blob).digest(), wanted):
            return f"{endpoint} {kind} {encoded}\n"
    raise ValueError("No ED25519 key for this loopback endpoint matched the guest console fingerprint. Existing trust was preserved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fingerprint", help="public ED25519 SHA-256 fingerprint already verified on this guest console")
    parser.add_argument("--batch", action="store_true", help="try existing SSH credentials without a password prompt")
    args = parser.parse_args()
    load()
    if args.fingerprint:
        finger = args.fingerprint
    else:
        if not sys.stdin.isatty():
            parser.error("use your terminal or supply the verified public --fingerprint")
        console()
        finger = input("\nPublic SHA256 fingerprint from the guest console: ").strip()
    scan = subprocess.run(["ssh-keyscan", "-T", "7", "-p", str(CFG["ssh_port"]),
                           "-t", "ed25519", "127.0.0.1"], text=True, capture_output=True, timeout=20)
    record = verified_record(scan.stdout, CFG["ssh_port"], finger)
    pin = LOCAL / "verified_hosts"
    with tempfile.NamedTemporaryFile(mode="w", dir=LOCAL, delete=False) as f:
        f.write(record)
        temp = Path(f.name)
    try:
        os.replace(temp, pin)
    finally:
        temp.unlink(missing_ok=True)
    print("Matched the guest console fingerprint. Project host key pinned.", flush=True)
    options = ["ssh", "-o", "StrictHostKeyChecking=yes", "-o", "UserKnownHostsFile=" + str(pin),
               "-o", "HostKeyAlgorithms=ssh-ed25519", "-S", str(LOCAL / "ssh.sock"),
               "-p", str(CFG["ssh_port"])]
    target = CFG["ssh_user"] + "@127.0.0.1"
    if (LOCAL / "ssh.sock").exists():
        # Avoid replacing an established control socket or discarding a live session.
        raise ValueError("An SSH control socket already exists. Check it using scripts/qnx.py wait before starting a new master.")
    if args.batch:
        options.extend(["-o", "BatchMode=yes"])
    subprocess.run([*options, "-MNf", target], check=True)
    print("Authenticated. CONTINUUM can now reuse the connection.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        sys.exit(str(error))
