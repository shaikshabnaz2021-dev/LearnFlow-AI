with open('src/api/routes/auth.py', 'rb') as f:
    content = f.read()

# Replace all CRLF with LF
content = content.replace(b'\r\n', b'\n')

# Also check for any weird characters around line 406
idx = content.find(b'get_subscription')
if idx >= 0:
    print("Found get_subscription at byte", idx)
    print(content[idx:idx+300])

with open('src/api/routes/auth.py', 'wb') as f:
    f.write(content)

print("Done")