import subprocess, sys
repo = r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI'
# Show the file from commit 6373fb3 (before the skip was added in 8a781d2)
r = subprocess.run(
    ['git', '-C', repo, 'show', '6373fb3:tests/integration/test_sprint2_features.py'],
    capture_output=True, text=True
)
sys.stdout.write(r.stdout)
sys.stderr.write(r.stderr)
