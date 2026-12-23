import sys
sys.path.insert(0, 'j:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI')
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
errors = []
for m in modules:
    try:
        importlib.import_module(m)
        print(f'OK: {m}', flush=True)
    except Exception as e:
        errors.append((m, str(e)))
        print(f'ERROR: {m}: {e}', flush=True)
if errors:
    print(f'IMPORT ERRORS: {len(errors)}', flush=True)
    sys.exit(1)
else:
    print('ALL IMPORTS OK', flush=True)
