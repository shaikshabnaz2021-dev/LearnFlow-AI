import sys
import traceback
sys.path.insert(0, 'j:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI')

try:
    import streamlit_app.main
    print("MAIN_IMPORT_OK")
except Exception as e:
    print(f"MAIN_IMPORT_ERROR: {e}")
    traceback.print_exc()
