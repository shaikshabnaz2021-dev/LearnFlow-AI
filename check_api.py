import sys
sys.path.insert(0,'.')
try:
    from src.api.main import create_app
    app = create_app()
    print('FASTAPI_OK')
    for r in app.routes:
        if hasattr(r,'path') and hasattr(r,'methods'):
            print(f"  {','.join(r.methods or [])} {r.path}")
except Exception as e:
    import traceback
    traceback.print_exc()
    print('FASTAPI_FAILED')
