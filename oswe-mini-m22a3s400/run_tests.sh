#!/usr/bin/env bash
set -e
pytest -q --maxfail=1 --junitxml=results/junit.xml | tee results/output.txt
python - <<'PY'
import json, time
print('Collecting metrics')
# minimal metrics for demonstration
metrics = {'timestamp': time.time()}
with open('results/metrics.json','w') as f:
    json.dump(metrics,f)
print('Saved results/metrics.json')
PY
