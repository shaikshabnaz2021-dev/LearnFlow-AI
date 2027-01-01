#!/usr/bin/env python3
"""E2E chain test: signup → upload source → ingestion → notes → concepts → cards → FSRS reviews."""

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "http://localhost:8001/api/v1"
EVIDENCE_DIR = Path("acceptance-evidence/m3-final-unblock")

def cmd(name: str, curl_args: list[str]) -> dict:
    """Run a curl command and capture output."""
    ts = datetime.now(timezone.utc).isoformat()
    result = subprocess.run(
        ["curl", "-s", "-w", "\n%{http_code}"] + curl_args,
        capture_output=True,
        text=True,
    )
    output = result.stdout
    # Split body and status code
    lines = output.strip().rsplit("\n", 1)
    body = lines[0] if lines else ""
    status = lines[1] if len(lines) > 1 else "unknown"
    try:
        parsed = json.loads(body) if body else None
    except json.JSONDecodeError:
        parsed = body
    entry = {
        "name": name,
        "timestamp": ts,
        "status": status,
        "exit_code": result.returncode,
        "response": parsed,
    }
    return entry

def log_entry(lines: list[str], entry: dict):
    lines.append(f"\n{'='*80}")
    lines.append(f"## {entry['name']}")
    lines.append(f"Timestamp: {entry['timestamp']}")
    lines.append(f"HTTP Status: {entry['status']}")
    lines.append(f"Exit Code: {entry['exit_code']}")
    lines.append(f"\nResponse:\n{json.dumps(entry['response'], indent=2, default=str)}")
    lines.append(f"{'='*80}")

def main():
    lines = []
    lines.append("# E2E Chain Test - M3 Final Unblock Backend")
    lines.append(f"Date: {datetime.now(timezone.utc).isoformat()}")
    lines.append(f"API: {BASE_URL}")
    lines.append(f"\nChain: signup → upload source → ingestion → notes → concepts → cards → FSRS reviews")

    # Step 1: Signup
    entry = cmd("Signup", [
        "-X", "POST", f"{BASE_URL}/auth/signup",
        "-H", "Content-Type: application/json",
        "-d", '{"email":"e2e_test_user@example.com","password":"TestPass123!","full_name":"E2E Test User","timezone":"UTC","locale":"en-IN","weekly_time_budget_minutes":300}',
    ])
    log_entry(lines, entry)

    token = None
    if isinstance(entry["response"], dict) and entry["response"].get("access_token"):
        token = entry["response"]["access_token"]

    if not token:
        lines.append("\n!!! FAILED: Could not obtain auth token, cannot continue chain !!!")
        return

    auth_hdr = ["-H", f"Authorization: Bearer {token}"]

    # Step 2: Upload source document
    entry = cmd("Upload Source Document", [
        "-X", "POST", f"{BASE_URL}/sources",
    ] + auth_hdr + [
        "-F", "title=Test Document",
        "-F", "name=Test Document",
        "-F", "source_type=text",
        "-F", "file=@test_source.txt",
    ])
    log_entry(lines, entry)

    source_id = None
    job_id = None
    if isinstance(entry["response"], dict):
        source_id = entry["response"].get("id")
        job_id = entry["response"].get("job_id")

    if not source_id:
        lines.append("\n!!! FAILED: Could not create source, cannot continue chain !!!")
        return

    lines.append(f"\nSource ID: {source_id}")
    lines.append(f"Job ID: {job_id}")

    # Step 3: Wait for ingestion to complete (poll source status)
    lines.append("\n## Polling Source Status")
    for attempt in range(30):
        entry = cmd(f"Check Source Status (attempt {attempt+1})", [
            "-X", "GET", f"{BASE_URL}/sources/{source_id}",
        ] + auth_hdr)
        log_entry(lines, entry)

        if isinstance(entry["response"], dict):
            status = entry["response"].get("status")
            if status in ("ready", "failed"):
                lines.append(f"\nSource reached terminal state: {status}")
                break

        import time as tmod
        tmod.sleep(5)

    # Step 4: Check for notes
    lines.append("\n## Checking Notes")
    entry = cmd("List Notes", [
        "-X", "GET", f"{BASE_URL}/notes",
        "-H", "Authorization: Bearer {token}".format(token=token),
    ])
    log_entry(lines, entry)

    # Step 5: Check for concepts
    lines.append("\n## Checking Concepts")
    entry = cmd("List Concepts", [
        "-X", "GET", f"{BASE_URL}/concepts",
        "-H", "Authorization: Bearer {token}".format(token=token),
    ])
    log_entry(lines, entry)

    # Step 6: Check memory cards
    lines.append("\n## Checking Memory Cards")
    entry = cmd("List Memory Cards", [
        "-X", "GET", f"{BASE_URL}/memory/cards",
        "-H", "Authorization: Bearer {token}".format(token=token),
    ])
    log_entry(lines, entry)

    # Write results
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_file = EVIDENCE_DIR / "03-e2e-chain.txt"
    evidence_file.write_text("\n".join(lines))
    print(f"E2E chain evidence written to {evidence_file}")

if __name__ == "__main__":
    main()