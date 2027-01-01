"""Check the effective entrypoint, live request statuses and screenshot set."""
import ast
import hashlib
import struct
import zlib
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
app = Path("streamlit_app/main.py").read_text(encoding="utf8")
tree = ast.parse(app)
pages = [
    (node.args[0].value, next(k.value.value for k in node.keywords if k.arg == "url_path"))
    for node in ast.walk(tree)
    if isinstance(node, ast.Call) and ast.unparse(node.func) == "st.Page"
]
assert len({path for _, path in pages}) == len(pages)
assert len([p for p, _ in pages if p == "app_pages/smart_revision.py"]) == 1
i = pages.index(("app_pages/smart_revision.py", "smart_revision"))
assert [path for _, path in pages[i-1:i+2]] == ["memory_vault", "smart_revision", "memory_coach"]
assert '_SIDEBAR_DUE_EXEMPT = {"todays_learning", "memory_vault", "smart_revision"}' in app
assert all(mark not in app for mark in ("<<<<<<<", "=======", ">>>>>>>", "urlsplit"))
print("PASS entrypoint registration, sequence, exemptions and conflict check")
lines = (here / "requests.log").read_text(encoding="ascii").splitlines()
events = [(m, path.removeprefix("/api/v1"), int(code)) for _, m, path, code, _ in map(str.split, lines)]
print("HTTP status counts", dict(Counter(s for _, _, s in events)))
assert all(200 <= status < 300 or (method, path, status) in {
    ("GET", "/learning/history", 404), ("GET", "/active-recall/question", 404)
} for method, path, status in events)
assert events.count(("POST", "/auth/login", 200)) == 2
assert events.count(("POST", "/exercises/free-recall/evaluate", 200)) == 2
patch = events.index(("PATCH", "/auth/me", 200))
login = events.index(("POST", "/auth/login", 200), patch)
assert ("GET", "/auth/me", 200) in events[login+1:]
for route in ["/sessions/active-topic", "/plans/today", "/sources", "/memory/cards",
              "/memory/cards/due", "/analytics/sessions/history", "/analytics/streaks",
              "/analytics/memory/cards/stats", "/analytics/mastery-summary", "/analytics/recall-trends"]:
    assert ("GET", route, 200) in events, route
print("PASS authenticated request sequence and live screen endpoints")
names = "todays-learning knowledge-bank memory-vault smart-revision active-recall history analytics profile".split()
widths = {"desktop": 1440, "tablet": 768, "mobile": 375}
files = {f"{n}-{device}.png": w for n in names for device, w in widths.items()}
assert {p.name for p in (here/"screenshots").glob("*.png")} == files.keys()
hashes = set()
for file, width in files.items():
    data = (here / "screenshots" / file).read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    w, h = struct.unpack(">II", data[16:24])
    assert w == width and h >= 812
    pos = 8
    while pos < len(data):
        size = int.from_bytes(data[pos:pos+4], "big")
        end = pos + 8 + size
        assert zlib.crc32(data[pos+4:end]) == int.from_bytes(data[end:end+4], "big")
        pos = end + 4
    assert pos == len(data) and data[-8:-4] == b"IEND"
    digest = hashlib.sha256(data).hexdigest()
    hashes.add(digest)
    print(f"screenshots/{file} {w}x{h} {digest}")
assert len(hashes) == 24
print("PASS 24 unique PNG files, 8 screens x 3 widths, all chunk checksums verified")
