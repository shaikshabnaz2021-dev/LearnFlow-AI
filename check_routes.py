import sys, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0,'.')

modules_to_test = [
    'src.api.routes.auth',
    'src.api.routes.memory',
    'src.api.routes.plans',
    'src.api.routes.analytics',
    'src.api.routes.sources',
]
for m in modules_to_test:
    try:
        __import__(m)
        print(f'OK: {m}')
    except Exception as e:
        print(f'FAIL: {m} -> {type(e).__name__}: {str(e)[:100]}')
