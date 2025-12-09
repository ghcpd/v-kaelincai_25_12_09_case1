#!/usr/bin/env bash
# Run pytest and collect results in results/results_post.json
pytest -q --json-report --json-report-file=results/results_post.json
RET=$?
python - << 'PY'
import json, sys
try:
    with open('results/results_post.json') as f:
        data = json.load(f)
    print('Test run summary:')
    print('  total:', data.get('summary', {}).get('total', 'n/a'))
    print('  passed:', data.get('summary', {}).get('passed', 'n/a'))
    print('  failed:', data.get('summary', {}).get('failed', 'n/a'))
except Exception as e:
    print('No json report found:', e)
sys.exit(RET)
PY
exit $RET
