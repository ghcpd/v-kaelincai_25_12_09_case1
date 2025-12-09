#!/bin/bash
# Run all tests for Greenfield Appointment Booking System

echo "Running Greenfield Appointment Booking System Tests..."

# Set environment
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"

# Run tests with coverage and timing
start_time=$(date +%s)

pytest tests/ -v --tb=short --durations=10 \
    --junitxml=results/test_results.xml \
    -o log_cli=true \
    -o log_cli_level=INFO \
    -o log_file=logs/test_run.log

end_time=$(date +%s)
duration=$((end_time - start_time))

# Generate summary
echo "=== Test Results Summary ==="
echo "Duration: ${duration}s"

# Count results
if [ -f results/test_results.xml ]; then
    total=$(grep -c "<testcase" results/test_results.xml)
    failures=$(grep -c "<failure>" results/test_results.xml)
    errors=$(grep -c "<error>" results/test_results.xml)
    passed=$((total - failures - errors))

    echo "Total Tests: $total"
    echo "Passed: $passed"
    echo "Failed: $failures"
    echo "Errors: $errors"

    if [ $failures -eq 0 ] && [ $errors -eq 0 ]; then
        echo "✅ All tests passed!"
        exit 0
    else
        echo "❌ Some tests failed. Check results/test_results.xml"
        exit 1
    fi
else
    echo "❌ No test results found"
    exit 1
fi