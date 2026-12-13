"""Serve the built workstation with disposable data for Playwright's process lifetime."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main(mode, port):
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise SystemExit("Build the workstation with npm run build before running Playwright.")
    with tempfile.TemporaryDirectory(prefix="continuum-browser-") as temporary:
        if mode == "local":
            from backend.api import create_app
            import uvicorn
            uvicorn.run(create_app(Path(temporary) / "jobs"), host="127.0.0.1", port=port)
        elif mode == "static":
            # Keep normal test runs independent of an existing developer export.
            site = Path(temporary) / "site"
            subprocess.run([sys.executable, str(ROOT / "scripts/export_explorer.py"), "--out", str(site)], check=True)
            handler = partial(SimpleHTTPRequestHandler, directory=site)
            with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
                def stop(signum, frame):
                    raise KeyboardInterrupt
                signal.signal(signal.SIGTERM, stop)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
        else:
            raise SystemExit("expected static or local")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
