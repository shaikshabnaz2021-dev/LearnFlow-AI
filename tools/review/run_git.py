"""Run git commands and write output to files."""
import subprocess
import sys

REPO = r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI'

def run(args, outfile):
    r = subprocess.run(['git', '-C', REPO] + args, capture_output=True, text=True, encoding='utf-8', errors='replace')
    with open(outfile, 'w', encoding='utf-8') as f:
        f.write(r.stdout)
        if r.stderr:
            f.write('\n--- STDERR ---\n')
            f.write(r.stderr)
    return r.returncode

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'log':
        run(['log', '--oneline', '-20'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_log.txt')
    elif cmd == 'show_test_8a781d2':
        run(['show', '8a781d2:tests/integration/test_sprint2_features.py'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_test_8a.txt')
    elif cmd == 'show_test_prev':
        # Show test file from parent of 8a781d2
        run(['show', '8a781d2~1:tests/integration/test_sprint2_features.py'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_test_prev.txt')
    elif cmd == 'show_test_9008b73':
        run(['show', '9008b73:tests/integration/test_sprint2_features.py'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_test_9008.txt')
    elif cmd == 'show_conftest':
        run(['show', 'HEAD:tests/conftest.py'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_conftest.txt')
    elif cmd == 'log_detail':
        run(['log', '--oneline', '--all', '--', 'tests/integration/test_sprint2_features.py'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_log_test.txt')
    elif cmd == 'diff_head':
        run(['diff', 'HEAD~1', 'HEAD', '--stat'], r'j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\tools\review\out_diff.txt')
