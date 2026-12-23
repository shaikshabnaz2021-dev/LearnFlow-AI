import sys, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0,'.')
modules = ['src.api.routes.auth','src.api.routes.memory','src.api.routes.plans','src.api.routes.analytics','src.api.routes.sources']
for m in modules:
    try:
        __import__(m)
        print('OK: ' + m)
    except Exception as e:
        print('FAIL: ' + m + ' -> ' + str(e)[:100])
