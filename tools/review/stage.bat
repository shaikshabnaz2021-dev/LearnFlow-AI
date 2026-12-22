@echo off
pushd j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI
git add streamlit_app/components/api_state.py
git add tests/integration/test_sprint2_features.py
git add .github/workflows/ci.yml
git add IMPLEMENTATION_STATUS.md
git status --short
popd
