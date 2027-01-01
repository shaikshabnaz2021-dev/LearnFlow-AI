with open('src/api/routes/auth.py', 'rb') as f:
    content = f.read()

# Find the exact bytes for the get_subscription function
idx = content.find(b'async def get_subscription')
if idx >= 0:
    # Print bytes with positions
    for i in range(idx, min(idx+200, len(content))):
        b = content[i]
        c = chr(b) if 32 <= b < 127 else '.'
        if b == 10: c = '\\n'
        elif b == 13: c = '\\r'
        elif b == 9: c = '\\t'
        print(f'{i:5d}: {b:3d} {c}')
else:
    print("Function not found")