@echo off
pushd j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI
git commit -F tools\review\commitmsg.txt
echo EXIT:%ERRORLEVEL%
git log --oneline -3
popd
