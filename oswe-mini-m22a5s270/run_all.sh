#!/usr/bin/env bash
set -euo pipefail
python -m pytest -q --disable-warnings --maxfail=1 | tee results/results_post.txt
