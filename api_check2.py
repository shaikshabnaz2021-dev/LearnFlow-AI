"""Check API routes in detail."""
import os
import sys
import warnings
import traceback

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

lines = []

def log(msg):
    lines.append(msg)


try:
    from src.api.main import create_app
    app = create_app()
    lines.append("FASTAPI_APP: created successfully")
    route_paths = {}
    for r in app.routes:
        if hasattr(r, "path"):
            methods = getattr(r, "methods", None)
            route_paths[r.path] = methods
            if methods:
                lines.append(f"  {','.join(sorted(methods))} {r.path}")
            else:
                lines.append(f"  (no methods) {r.path}")
except Exception as e:
    lines.append("FASTAPI_APP: FAILED")
    lines.append(traceback.format_exc()[-800:])
    route_paths = {}

endpoint_to_check = [
    "/api/v1/auth/me",
    "/api/v1/plans/today",
    "/api/v1/analytics/dashboard",
    "/api/v1/memory/cards/due",
    "/api/v1/memory/mastery/weak",
    "/api/v1/memory/reviews/stats",
    "/api/v1/sources",
    "/api/v1/plans",
    "/api/v1/plans/sessions",
]

lines.append("\n--- ENDPOINT CHECK ---")
for ep in endpoint_to_check:
    found = ep in route_paths
    lines.append(f"{'FOUND' if found else 'MISSING'}: {ep}")

with open("api_check_results2.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
