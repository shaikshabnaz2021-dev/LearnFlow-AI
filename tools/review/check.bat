@echo off
pushd j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI
echo === CrossTenant in test file ===
findstr /n "CrossTenant" tests\integration\test_sprint2_features.py
echo.
echo === continue-on-error in CI ===
findstr /n "continue-on-error" .github\workflows\ci.yml
echo.
echo === contract-tests in CI ===
findstr /n "contract-tests" .github\workflows\ci.yml
echo.
echo === IMPLEMENTATION_STATUS out-of-scope section ===
findstr /n "OUT-OF-SCOPE\|independent review\|Independent Review" IMPLEMENTATION_STATUS.md
echo.
echo === git log ===
git log --oneline -3
popd
