"""
Integration test demonstrating the set ordering issue in a realistic scenario.
"""
import subprocess
import json
import pytest


def test_multiple_process_instances_produce_different_results():
    """
    Integration test: Launch multiple Python processes with different hash seeds.
    
    ❌ EXPECTED TO FAIL: Different PYTHONHASHSEED values lead to different
    output ordering, simulating multi-instance deployment scenarios.
    """
    test_script = """
import sys
sys.path.insert(0, 'c:/BugBash/issue_project')
from src.api import aggregate_tags, TagRequest

request = TagRequest(tags=["alpha", "beta", "gamma", "delta", "epsilon"])
response = aggregate_tags(request)
print(response.tags_csv)
"""
    
    results = []
    
    # Simulate 3 different process instances with different hash seeds
    for seed in [0, 1, 2]:
        result = subprocess.run(
            ["python", "-c", test_script],
            capture_output=True,
            text=True,
            env={"PYTHONHASHSEED": str(seed)}
        )
        
        if result.returncode == 0:
            output = result.stdout.strip()
            results.append(output)
    
    # All instances should produce identical output for identical input
    if len(results) >= 2:
        assert all(r == results[0] for r in results), (
            f"Different process instances produced different outputs:\n" +
            "\n".join(f"  Seed {i}: {r}" for i, r in enumerate(results))
        )
