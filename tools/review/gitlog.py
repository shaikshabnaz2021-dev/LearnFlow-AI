import subprocess, sys
repo = r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI'
r = subprocess.run(['git', '-C', repo, 'log', '--oneline', '-10'], capture_output=True, text=True)
print(r.stdout)
print(r.stderr, file=sys.stderr)
