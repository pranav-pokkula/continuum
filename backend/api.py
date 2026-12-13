"""Start with python -m uvicorn backend.api:app --host 127.0.0.1."""
import json
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine.native_adapter import require_supported
from engine.scenario import digest, parse_json, validate_scenario
from . import catalog as data
from . import research
from .jobs import Busy, Jobs


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scenario: str = Field(min_length=1, max_length=96)


def readiness():
    proc = subprocess.run([sys.executable, str(data.ROOT / "scripts/qnx.py"), "doctor", "--json"],
                          capture_output=True, text=True, check=True, timeout=24)
    return json.loads(proc.stdout)


def create_app(storage=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.jobs = Jobs(storage or data.ROOT / ".continuum")
        try:
            yield
        finally:
            app.state.jobs.close()

    app = FastAPI(title="CONTINUUM", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])

    @app.middleware("http")
    async def local_requests(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin and urlparse(origin).hostname not in {"localhost", "127.0.0.1", "::1"}:
                return JSONResponse({"detail": "Only local workstation requests can change state"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"detail": exc.args[0]}, status_code=404)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc), "verdict": "INCONCLUSIVE"}, status_code=422)

    @app.get("/api/passports/{key}/passport.json")
    def passport_record(key: str):
        from .passports import passport
        return passport(key)

    @app.get("/api/passports/{key}/evidence.json")
    def passport_observations(key: str):
        from .passports import observations
        return observations(key)

    @app.get("/api/passports/{key}/index.html", response_class=HTMLResponse)
    def passport_report(key: str):
        from .passports import report
        return report(key)

    @app.get("/api/catalog")
    def catalog():
        return data.catalog()

    @app.get("/api/research/counter")
    def counter_experiment():
        return research.counter()

    @app.post("/api/research/counter/check/{mode}/{sample}")
    async def check_counter_certificate(mode: str, sample: str, request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 1024 * 1024:
                raise HTTPException(413, "Certificate exceeds 1 MiB")
            body.extend(chunk)
        candidate = parse_json(bytes(body)) if body else None
        if body and not isinstance(candidate, dict):
            return {"result":"REJECTED","detail":"Certificate must be an object"}
        return research.check(mode, sample, candidate)

    @app.get("/api/doctor")
    def doctor():
        try:
            return readiness()
        except (OSError, ValueError, subprocess.SubprocessError):
            return {"target_ready": False, "build_ready": False, "artifacts_ready": False,
                    "detail": "The local readiness check could not complete"}

    @app.get("/api/scenarios/{sid}")
    def scenario(sid: str):
        return data.scenario(sid)

    def analyse(sid, key):
        run = None
        if key.startswith("run-"):
            if app.state.jobs.get(key)["scenario"] != sid:
                raise ValueError("experiment and scenario differ")
            run = app.state.jobs.output(key)
        return data.analysis(sid, key, run)

    @app.get("/api/scenarios/{sid}/analysis")
    def analysis(sid: str, bundle: str = "none"):
        return analyse(sid, bundle)

    @app.get("/api/scenarios/{sid}/report")
    def report(sid: str, bundle: str = "none"):
        return JSONResponse(analyse(sid, bundle)["report"],
                            headers={"Content-Disposition": 'attachment; filename="release-report.json"'})

    @app.post("/api/validate")
    async def validate(request: Request):
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > 1024 * 1024:
                raise HTTPException(413, "Scenario exceeds 1 MiB")
            content.extend(chunk)
        s = parse_json(bytes(content))
        validate_scenario(s)
        return {"valid": True, "id": s["id"], "sha256": digest(s)}

    @app.get("/api/experiments")
    def history():
        return app.state.jobs.list()

    @app.post("/api/experiments", status_code=202)
    def start(request: RunRequest):
        require_supported(data.scenario(request.scenario))
        status = doctor()
        if not status["target_ready"] or not status["artifacts_ready"]:
            raise HTTPException(409, status.get("detail") or "Target or compiled artifacts unavailable")
        try:
            return app.state.jobs.start(request.scenario)
        except Busy as exc:
            raise HTTPException(409, str(exc))

    @app.get("/api/experiments/{key}")
    def experiment(key: str):
        row = app.state.jobs.get(key)
        folder = app.state.jobs.output(key)
        row["bundle_available"] = (folder / "manifest.json").is_file()
        row["events"] = []
        raw = folder / "runner.stdout"
        if raw.is_file():
            for line in raw.read_bytes()[:1048576].splitlines():
                try:
                    row["events"].append(json.loads(line))
                except (UnicodeDecodeError, ValueError):
                    break
        return row

    @app.delete("/api/experiments/{key}")
    def cancel(key: str):
        return app.state.jobs.cancel(key)

    # The tutorial links only to these reviewed records, sources and guides.
    tutorial_files = {
        "evidence/challenges/qnx-counter/events.jsonl", "evidence/challenges/qnx-counter-repeat/events.jsonl",
        "native/ambiguity/record.c", "native/ambiguity/tests/mutation-final.json",
        "docs/TRANSPORT.md", "docs/VALIDATION.md", "docs/REPRODUCTION.md", "docs/SCENARIOS.md",
        "docs/QNX_TECHNOLOGIES.md", "EVIDENCE_INDEX.md",
    }
    def resource_handler(relative_path):
        def serve_file():
            return FileResponse(data.ROOT / relative_path, media_type="text/plain")
        return serve_file

    for path in sorted(tutorial_files):
        app.add_api_route("/" + path, resource_handler(path), methods=["GET"], include_in_schema=False)

    app.mount("/docs/codelab", StaticFiles(directory=data.ROOT / "docs/codelab", html=True), name="tutorial")
    if (data.ROOT / "frontend/dist/index.html").is_file():
        app.mount("/", StaticFiles(directory=data.ROOT / "frontend/dist", html=True), name="workstation")
    return app


app = create_app()
