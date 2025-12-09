# Run pytest and collect results
pytest -q --maxfail=1 | Tee-Object -FilePath .\results\results_post.txt
if ($LASTEXITCODE -eq 0) { exit 0 } else { exit 1 }
