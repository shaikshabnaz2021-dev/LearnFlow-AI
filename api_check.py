"""Self-contained API check script — sets env vars internally."""
import os
import sys
import warnings
import traceback

# Set required env vars before any src import
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://learnflow:learnflow@localhost:5432/learnflow")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("DEBUG", "true")
os.environ.setdefault("JWT_ALGORITHM", "RS256")
os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-startup")
os.environ.setdefault("S3_BUCKET_NAME", "learnflow-dev")
os.environ.setdefault("SQS_INGEST_QUEUE_URL", "http://localhost:4566/000000000000/ingest-queue")
os.environ.setdefault("SQS_AI_QUEUE_URL", "http://localhost:4566/000000000000/ai-queue")
os.environ.setdefault("COGNITO_USER_POOL_ID", "dummy")
os.environ.setdefault("COGNITO_CLIENT_ID", "dummy")
os.environ.setdefault("COGNITO_CLIENT_SECRET", "dummy")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")

OUT = "api_check_results.txt"
lines = []


def log(msg):
    lines.append(msg)
    sys.stdout.write(msg + "\n")
    sys.stdout.flush()


log("SCRIPT_START")

mods = [
    "src.api.routes.auth",
    "src.api.routes.memory",
    "src.api.routes.plans",
    "src.api.routes.analytics",
    "src.api.routes.sources",
]
for m in mods:
    try:
        __import__(m)
        log(f"OK: {m}")
    except Exception as e:
        log(f"FAIL: {m} -> {type(e).__name__}: {str(e)[:150]}")

try:
    from src.api.main import create_app

    app = create_app()
    log("FASTAPI_APP: created successfully")
    for r in app.routes:
        if hasattr(r, "path") and hasattr(r, "methods"):
            log(f"  {','.join(sorted(r.methods or []))} {r.path}")
except Exception as e:
    log(f"FASTAPI_APP: FAILED")
    log(traceback.format_exc()[-600:])

log("SCRIPT_DONE")

try:
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    sys.stdout.write(f"Results written to {OUT}\n")
except Exception as e:
    sys.stdout.write(f"Could not write results: {e}\n")
