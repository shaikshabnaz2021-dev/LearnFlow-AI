#!/usr/bin/env python3
"""Fix line endings in auth.py"""

with open('src/api/routes/auth.py', 'rb') as f:
    content = f.read()

# Replace all CRLF with LF
content = content.replace(b'\r\n', b'\n')
content = content.replace(b'\r', b'\n')

with open('src/api/routes/auth.py', 'wb') as f:
    f.write(content)

print("Fixed line endings in auth.py")