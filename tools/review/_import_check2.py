import sys
import os
sys.path.insert(0, 'j:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI')

# Suppress streamlit warnings
import logging
logging.disable(logging.WARNING)

modules = [
    'streamlit_app.main',
    'streamlit_app.components.sidebar',
    'streamlit_app.components.header',
    'streamlit_app.components.today_learning',
    'streamlit_app.components.learning_plan',
    'streamlit_app.components.learning_progress',
    'streamlit_app.components.recommended_methods',
    'streamlit_app.components.memory_vault',
    'streamlit_app.components.smart_revision',
    'streamlit_app.components.session_preview',
    'streamlit_app.components.api_state',
    'streamlit_app.theme.tokens',
    'streamlit_app.theme.styles',
    'streamlit_app.app_pages.dashboard',
]
import importlib, traceback

results = []
errors = []
for m in modules:
    try:
        importlib.import_module(m)
        results.append(f'OK: {m}')
    except Exception as e:
        errors.append((m, str(e)))
        results.append(f'ERROR: {m}: {e}')

outfile = 'j:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI/tools/review/import_results.txt'
with open(outfile, 'w') as f:
    for r in results:
        f.write(r + '\n')
    if errors:
        f.write(f'IMPORT_ERRORS: {len(errors)}\n')
        sys.exit(1)
    else:
        f.write('ALL_IMPORTS_OK\n')
