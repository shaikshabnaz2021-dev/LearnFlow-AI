"""Inspect local OpenAPI paths and confirm the registered recall placeholder."""

import asyncio
import inspect

from fastapi import HTTPException

from src.api.main import app
from src.api.routes import exercises

paths = app.openapi()["paths"]
for entry in [
    "GET /users/me",
    "PATCH /users/me",
    "GET /billing/subscription",
    "GET /billing/usage",
    "GET /billing/history",
    "POST /exercises/free-recall/evaluate",
    "GET /sessions/history",
    "GET /analytics/streaks",
    "GET /analytics/recall-trends",
    "GET /analytics/mastery-summary",
    "GET /memory/cards/stats",
]:
    method, path = entry.split()
    print(
        entry,
        "registered" if method.lower() in paths.get("/api/v1" + path, {}) else "no exact route",
    )
handler = next(
    r.endpoint for r in exercises.router.routes if r.path == "/exercises/free-recall/evaluate"
)
if "HTTP_501_NOT_IMPLEMENTED" not in inspect.getsource(handler):
    raise SystemExit("Recall handler changed. Review it before testing.")
try:
    asyncio.run(handler(request=None, request_data={}, current_user_id="test"))
except HTTPException as exc:
    print(exc.status_code, exc.detail)
