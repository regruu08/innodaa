"""FastAPI web server exposing the Click Coding Task Factory prototype."""

from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import runner
from factory.composer import RECIPES

LOGGER = logging.getLogger(__name__)
STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"
_DOWNLOAD_ID_RE = re.compile(r"^[a-f0-9]{32}$")

_RATE_LIMIT_MAX = 6
_RATE_LIMIT_WINDOW_SEC = 60.0
_RATE_BUCKETS: OrderedDict[str, deque[float]] = OrderedDict()
_MAX_CLIENTS = 4096
_RATE_LOCK = threading.Lock()


class TaskActionRequest(BaseModel):
    """Validated task selection payload for live generation or mutation checks."""

    task_id: str = Field(
        default="click-prompt-retry-limit",
        min_length=1,
        max_length=80,
        description="A portfolio task or an ID from /api/recipes.",
    )


def _client_key(request: Request) -> str:
    # Only the ASGI server may interpret headers from explicitly trusted proxies.
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(request: Request) -> None:
    key = _client_key(request)
    with _RATE_LOCK:
        now = time.monotonic()
        while (
            _RATE_BUCKETS and now - next(iter(_RATE_BUCKETS.values()))[-1] >= _RATE_LIMIT_WINDOW_SEC
        ):
            _RATE_BUCKETS.popitem(last=False)
        if key not in _RATE_BUCKETS and len(_RATE_BUCKETS) >= _MAX_CLIENTS:
            raise HTTPException(status_code=429, detail="Server busy. Try again in a minute.")
        bucket = _RATE_BUCKETS.setdefault(key, deque())
        while bucket and now - bucket[0] >= _RATE_LIMIT_WINDOW_SEC:
            bucket.popleft()
        if len(bucket) >= _RATE_LIMIT_MAX:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded (max 6 actions per 60 seconds). Retry shortly.",
            )
        bucket.append(now)
        _RATE_BUCKETS.move_to_end(key)


def _load_index_html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    application.state.index_html = _load_index_html()
    application.state.portfolio = runner.get_portfolio_summary()
    application.state.health = runner.get_health_info()
    yield


app = FastAPI(
    title="Click Coding Task Factory",
    version="0.1.0",
    description=(
        "Automated Harbor 0.25.x benchmark task factory for Pallets Click 8.5.1 "
        "(live worktree AST synthesis, pytest grading, mutation negative controls, and portfolio audit)."
    ),
    lifespan=_lifespan,
)


app.mount("/static", StaticFiles(directory=STATIC_INDEX.parent), name="static")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root() -> HTMLResponse:
    """Serve the evaluator workbench HTML interface."""
    html = getattr(app.state, "index_html", None) or _load_index_html()
    return HTMLResponse(
        content=html,
        headers={
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


@app.get("/health", tags=["System"])
def health() -> dict[str, Any]:
    """Return startup and Click checkout readiness without spawning subprocesses."""
    cached = getattr(app.state, "health", None)
    if isinstance(cached, dict):
        return cached
    return runner.get_health_info()


@app.get("/api/portfolio", tags=["Delivered Portfolio"])
def api_portfolio() -> dict[str, Any]:
    """Return the 5 pre-verified Harbor 0.25.0 tasks and trial records from runs/judge-final."""
    cached = getattr(app.state, "portfolio", None)
    if isinstance(cached, dict):
        return cached
    return runner.get_portfolio_summary()


@app.get("/api/recipes", tags=["Live Prototype"])
def api_recipes() -> list[dict[str, str]]:
    """Enumerate supported combinations without accepting user-supplied code."""
    return [r.describe() for r in RECIPES.values()]


@app.post("/api/verify-batch", tags=["Delivered Portfolio"])
def api_verify_batch(request: Request) -> JSONResponse:
    """Re-verify all 5 delivered packages and 10 raw JUnit XML trials offline."""
    _enforce_rate_limit(request)
    try:
        return JSONResponse(content=runner.run_verify_batch())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Archived evidence failed validation.") from exc
    except Exception as exc:
        LOGGER.exception("Batch verification failed")
        raise HTTPException(
            status_code=500, detail="Batch verification encountered an error."
        ) from exc


@app.post("/api/inspect-repo", tags=["Live Prototype"])
def api_inspect_repo(request: Request) -> JSONResponse:
    """Run read-only AST span scan, regression indexing, and upstream novelty check."""
    _enforce_rate_limit(request)
    try:
        return JSONResponse(content=runner.run_repo_inspection())
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(
            status_code=400, detail="Check the pinned Click checkout and origin/main."
        ) from exc
    except Exception as exc:
        LOGGER.exception("Repository inspection failed")
        raise HTTPException(status_code=500, detail="Repository inspection failed.") from exc


@app.post("/api/generate", tags=["Live Prototype"])
def api_generate(payload: TaskActionRequest, request: Request) -> JSONResponse:
    """Synthesize one task live on a detached Click 8.5.1 worktree and grade base vs. patched."""
    _enforce_rate_limit(request)
    try:
        return JSONResponse(content=runner.run_live_generation(payload.task_id))
    except runner.RunnerBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Select a supported task and check the clean Click checkout."
        ) from exc
    except Exception as exc:
        LOGGER.exception("Live task synthesis failed")
        raise HTTPException(status_code=500, detail="Live task generation failed.") from exc


@app.get("/api/generate/stream", tags=["Live Prototype"])
def api_generate_stream(
    request: Request,
    task_id: str = Query(default="click-prompt-retry-limit", min_length=1, max_length=80),
) -> StreamingResponse:
    """Stream SSE progress events while synthesizing and scoring a live Harbor task package."""
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        raise HTTPException(status_code=403, detail="Open the workbench to start a run.")
    if task_id not in runner.ALLOWED_TASK_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported task_id: {task_id}")
    _enforce_rate_limit(request)

    events: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()

    def on_stage(stage: str, message: str, detail: dict[str, Any] | None) -> None:
        events.put(("stage", {"stage": stage, "message": message, "detail": detail or {}}))

    def worker() -> None:
        try:
            result = runner.run_live_generation(task_id, on_stage=on_stage)
            events.put(("result", result))
        except runner.RunnerBusyError as exc:
            events.put(("error", {"status": 409, "message": str(exc)}))
        except ValueError:
            events.put(
                (
                    "error",
                    {"status": 400, "message": "Check the clean Click checkout and origin/main."},
                )
            )
        except Exception:
            LOGGER.exception("Streaming live generation failed")
            events.put(
                ("error", {"status": 500, "message": "Live synthesis encountered an error."})
            )
        finally:
            events.put(None)

    threading.Thread(target=worker, daemon=True).start()

    def iter_sse() -> Iterator[str]:
        while True:
            item = events.get()
            if item is None:
                break
            event_name, data = item
            yield f"event: {event_name}\ndata: {json.dumps(data)}\n\n"

    return StreamingResponse(
        iter_sse(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/download/{download_id}", tags=["Live Prototype"])
def api_download(download_id: str) -> FileResponse:
    """Download an exported Harbor 0.25.0 ZIP package generated in the live session."""
    if not _DOWNLOAD_ID_RE.fullmatch(download_id):
        raise HTTPException(status_code=422, detail="Invalid download identifier format.")
    zip_path = (runner.DOWNLOAD_DIR / f"{download_id}.zip").resolve()
    if not zip_path.is_relative_to(runner.DOWNLOAD_DIR.resolve()) or not zip_path.is_file():
        raise HTTPException(status_code=404, detail="Download package not found or expired.")
    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=f"harbor-task-{download_id[:8]}.zip",
    )


@app.post("/api/mutation-demo", tags=["Live Prototype"])
def api_mutation_demo(payload: TaskActionRequest, request: Request) -> JSONResponse:
    """Inject a targeted bug into the oracle patch and verify test suite catches it."""
    _enforce_rate_limit(request)
    try:
        return JSONResponse(content=runner.run_mutation_control(payload.task_id))
    except runner.RunnerBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Select a supported task and check the clean Click checkout."
        ) from exc
    except Exception as exc:
        LOGGER.exception("Mutation control check failed")
        raise HTTPException(status_code=500, detail="Mutation check failed.") from exc
