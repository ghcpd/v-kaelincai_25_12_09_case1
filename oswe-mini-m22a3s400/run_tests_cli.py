import importlib
import inspect
import traceback

mod = importlib.import_module('tests.test_post_change')

results = []
for name, obj in inspect.getmembers(mod):
    if name.startswith('test_') and inspect.isfunction(obj):
        try:
            if hasattr(mod, 'setup_function'):
                try:
                    mod.setup_function()
                except Exception:
                    pass
            obj()
            results.append((name, 'PASS', None))
        except AssertionError as e:
            results.append((name, 'FAIL', str(e)))
        except Exception as e:
            tb = traceback.format_exc()
            results.append((name, 'ERROR', tb))

print('Test results:')
for r in results:
    print('{:30} {:6} {}'.format(r[0], r[1], r[2] or ''))

failed = [r for r in results if r[1] != 'PASS']
if failed:
    print('\nFailures:')
    for f in failed:
        print(f)
    raise SystemExit(1)

print('\nAll tests passed')
