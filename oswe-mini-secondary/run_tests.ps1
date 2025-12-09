# PowerShell script to run tests
python -m pip install -r requirements.txt; pytest -q; if($LASTEXITCODE -ne 0){ exit $LASTEXITCODE }
