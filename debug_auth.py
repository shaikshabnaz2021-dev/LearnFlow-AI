with open('src/api/routes/auth.py', 'rb') as f:
    content = f.read()

# Find the exact bytes around line 406
idx = content.find(b'async def get_subscription')
if idx >= 0:
    # Print 300 bytes around that position
    start = max(0, idx - 50)
    end = min(len(content), idx + 300)
    snippet = content[start:end]
    for i, b in enumerate(snippet):
        pos = start + i
        char = chr(b) if 32 <= b < 127 else '?'
        if b in (10, 13):
            char = '\\n' if b == 10 else '\\r'
        print(f'{pos:4d}: {b:3d} ({char})')
else:
    print("Function not found")