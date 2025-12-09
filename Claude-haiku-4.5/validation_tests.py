#!/usr/bin/env python3
"""
Complete validation test suite for Tag Aggregation Service v2
Tests the core functionality without FastAPI dependency conflicts
"""

import sys
import os
import subprocess
import time
from src.processor import TagProcessor
from src.models import TagOptions, SortOrder, DedupeMode

# Color codes for terminal output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
RESET = '\033[0m'
BOLD = '\033[1m'

# Test counters
tests_run = 0
tests_passed = 0
tests_failed = 0


def print_header(text):
    """Print formatted header"""
    print(f"\n{CYAN}{BOLD}{'='*70}{RESET}")
    print(f"{CYAN}{BOLD}{text}{RESET}")
    print(f"{CYAN}{BOLD}{'='*70}{RESET}\n")


def print_test(name):
    """Print test name"""
    global tests_run
    tests_run += 1
    print(f"[{tests_run}] {name}...", end=" ")


def pass_test(message=""):
    """Mark test as passed"""
    global tests_passed
    tests_passed += 1
    print(f"{GREEN}✅ PASS{RESET}")
    if message:
        print(f"    {message}")


def fail_test(message=""):
    """Mark test as failed"""
    global tests_failed
    tests_failed += 1
    print(f"{RED}❌ FAIL{RESET}")
    if message:
        print(f"    {RED}Error: {message}{RESET}")


# ============================================================================
# TEST CATEGORY 1: IDEMPOTENCY TESTS (CRITICAL)
# ============================================================================

def test_category_idempotency():
    print_header("TEST CATEGORY 1: IDEMPOTENCY VALIDATION (CRITICAL)")
    
    # Test 1.1: Same input produces same output (multiple calls)
    print_test("Same input produces identical output across 10 calls")
    try:
        tags = ["python", "fastapi", "testing", "bug", "set", "order"]
        outputs = []
        for i in range(10):
            csv, count, _ = TagProcessor.process_tags(tags)
            outputs.append(csv)
        
        # All outputs should be identical
        if all(o == outputs[0] for o in outputs):
            pass_test(f"All 10 calls returned: '{outputs[0]}'")
        else:
            fail_test(f"Outputs differ: {set(outputs)}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 1.2: Order-independent idempotency
    print_test("Order-independent output (different input orders)")
    try:
        test_cases = [
            ["a", "b", "c", "d"],
            ["d", "c", "b", "a"],
            ["b", "d", "a", "c"],
            ["c", "a", "d", "b"]
        ]
        outputs = []
        for tags in test_cases:
            csv, _, _ = TagProcessor.process_tags(tags)
            outputs.append(csv)
        
        expected = "a,b,c,d"
        if all(o == expected for o in outputs):
            pass_test(f"All orders produced: '{expected}'")
        else:
            fail_test(f"Got: {set(outputs)}, Expected: {expected}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 1.3: Snapshot consistency
    print_test("Snapshot consistency (expected output matching)")
    try:
        test_cases = [
            (["api", "backend", "service"], "api,backend,service"),
            (["z", "a", "m"], "a,m,z"),
            (["3", "1", "2"], "1,2,3")
        ]
        all_match = True
        for tags, expected in test_cases:
            csv, _, _ = TagProcessor.process_tags(tags)
            if csv != expected:
                all_match = False
                break
        
        if all_match:
            pass_test("All snapshots matched expected outputs")
        else:
            fail_test(f"Snapshot mismatch: got '{csv}', expected '{expected}'")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# TEST CATEGORY 2: DEDUPLICATION & PROCESSING
# ============================================================================

def test_category_processing():
    print_header("TEST CATEGORY 2: DEDUPLICATION & SORTING")
    
    # Test 2.1: Basic deduplication
    print_test("Basic deduplication works correctly")
    try:
        tags = ["python", "python", "fastapi", "testing", "fastapi"]
        csv, count, metadata = TagProcessor.process_tags(tags)
        if csv == "fastapi,python,testing" and count == 3:
            pass_test(f"Input: 5 tags → Output: 3 unique ('{csv}')")
        else:
            fail_test(f"Expected 3 unique, got {count}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 2.2: Empty tags list
    print_test("Empty tags list handling")
    try:
        csv, count, _ = TagProcessor.process_tags([])
        if csv == "" and count == 0:
            pass_test("Empty input returns empty output")
        else:
            fail_test(f"Expected empty, got '{csv}' with count {count}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 2.3: Single tag
    print_test("Single tag handling")
    try:
        csv, count, _ = TagProcessor.process_tags(["solo"])
        if csv == "solo" and count == 1:
            pass_test("Single tag returned correctly")
        else:
            fail_test(f"Expected 'solo', got '{csv}'")
    except Exception as e:
        fail_test(str(e))
    
    # Test 2.4: All duplicates
    print_test("All duplicates (same tag repeated)")
    try:
        csv, count, _ = TagProcessor.process_tags(["same", "same", "same", "same"])
        if csv == "same" and count == 1:
            pass_test("Duplicate tags reduced to single unique")
        else:
            fail_test(f"Expected 1 unique, got {count}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 2.5: Case-sensitive deduplication
    print_test("Case-sensitive deduplication (different cases = different tags)")
    try:
        csv, count, _ = TagProcessor.process_tags(["Python", "python", "PYTHON"])
        if count == 3:
            pass_test(f"3 different cases treated as 3 unique: '{csv}'")
        else:
            fail_test(f"Expected 3 unique, got {count}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 2.6: Special characters
    print_test("Special characters in tags")
    try:
        tags = ["tag-1", "tag_2", "tag.3", "tag@4"]
        csv, count, _ = TagProcessor.process_tags(tags)
        if count == 4:
            pass_test(f"Special chars preserved: '{csv}'")
        else:
            fail_test(f"Expected 4 tags, got {count}")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# TEST CATEGORY 3: PERFORMANCE & METRICS
# ============================================================================

def test_category_performance():
    print_header("TEST CATEGORY 3: PERFORMANCE VALIDATION")
    
    # Test 3.1: Large tag list performance
    print_test("Large tag list (1000 tags) processing time")
    try:
        tags = [f"tag{i}" for i in range(1000)]
        start = time.perf_counter()
        csv, count, metadata = TagProcessor.process_tags(tags)
        elapsed_ms = (time.perf_counter() - start) * 1000
        
        if count == 1000 and elapsed_ms < 100:
            pass_test(f"1000 unique tags in {elapsed_ms:.2f}ms")
        else:
            fail_test(f"Processing took {elapsed_ms:.2f}ms (expected < 100ms)")
    except Exception as e:
        fail_test(str(e))
    
    # Test 3.2: Heavy deduplication performance
    print_test("Heavy deduplication (1000 tags, 10 unique)")
    try:
        tags = [f"tag{i % 10}" for i in range(1000)]
        start = time.perf_counter()
        csv, count, metadata = TagProcessor.process_tags(tags)
        elapsed_ms = (time.perf_counter() - start) * 1000
        
        if count == 10 and elapsed_ms < 50:
            pass_test(f"Dedup 1000→10 in {elapsed_ms:.2f}ms")
        else:
            fail_test(f"Processing took {elapsed_ms:.2f}ms")
    except Exception as e:
        fail_test(str(e))
    
    # Test 3.3: Consistent processing time
    print_test("Consistent processing time across calls")
    try:
        tags = ["test", "performance", "consistency"]
        times = []
        for _ in range(100):
            start = time.perf_counter()
            TagProcessor.process_tags(tags)
            times.append((time.perf_counter() - start) * 1000)
        
        avg_time = sum(times) / len(times)
        max_time = max(times)
        if max_time < 5:  # No call should exceed 5ms
            pass_test(f"Avg: {avg_time:.3f}ms, Max: {max_time:.3f}ms")
        else:
            fail_test(f"Max time {max_time:.3f}ms exceeds threshold")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# TEST CATEGORY 4: CROSS-PROCESS CONSISTENCY (CRITICAL)
# ============================================================================

def test_category_cross_process():
    print_header("TEST CATEGORY 4: CROSS-PROCESS CONSISTENCY")
    
    # Test 4.1: Different PYTHONHASHSEED values
    print_test("Output consistency across different PYTHONHASHSEED values")
    try:
        test_script = """
import sys
sys.path.insert(0, 'C:/c/workspace/Claude-haiku-4.5')
from src.processor import TagProcessor
tags = ["alpha", "beta", "gamma", "delta", "epsilon"]
csv, _, _ = TagProcessor.process_tags(tags)
print(csv)
"""
        
        results = []
        for seed in [0, 1, 42]:
            env = os.environ.copy()
            env["PYTHONHASHSEED"] = str(seed)
            result = subprocess.run(
                [sys.executable, "-c", test_script],
                capture_output=True,
                text=True,
                env=env
            )
            if result.returncode == 0:
                results.append(result.stdout.strip())
        
        if len(results) >= 3 and all(r == results[0] for r in results):
            pass_test(f"All seeds produced: '{results[0]}'")
        else:
            fail_test(f"Inconsistent outputs: {set(results)}")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# TEST CATEGORY 5: SORTING OPTIONS
# ============================================================================

def test_category_options():
    print_header("TEST CATEGORY 5: SORTING OPTIONS")
    
    # Test 5.1: Ascending sort (default)
    print_test("Ascending sort order (default)")
    try:
        tags = ["z", "a", "m"]
        csv, _, _ = TagProcessor.process_tags(tags)
        if csv == "a,m,z":
            pass_test(f"Ascending: '{csv}'")
        else:
            fail_test(f"Expected 'a,m,z', got '{csv}'")
    except Exception as e:
        fail_test(str(e))
    
    # Test 5.2: Descending sort
    print_test("Descending sort order")
    try:
        tags = ["a", "z", "m"]
        options = TagOptions(sort_order=SortOrder.DESC)
        csv, _, _ = TagProcessor.process_tags(tags, options)
        if csv == "z,m,a":
            pass_test(f"Descending: '{csv}'")
        else:
            fail_test(f"Expected 'z,m,a', got '{csv}'")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# TEST CATEGORY 6: METADATA & HASHING
# ============================================================================

def test_category_metadata():
    print_header("TEST CATEGORY 6: METADATA & HASHING")
    
    # Test 6.1: Input hash generation
    print_test("Input hash generation (for cache keys)")
    try:
        tags1 = ["a", "b", "c"]
        tags2 = ["c", "b", "a"]  # Same tags, different order
        
        _, _, metadata1 = TagProcessor.process_tags(tags1)
        _, _, metadata2 = TagProcessor.process_tags(tags2)
        
        # Hashes should be identical for same input (order-independent)
        if metadata1["input_hash"] == metadata2["input_hash"]:
            pass_test(f"Order-independent hash: '{metadata1['input_hash']}'")
        else:
            fail_test(f"Hashes differ: {metadata1['input_hash']} vs {metadata2['input_hash']}")
    except Exception as e:
        fail_test(str(e))
    
    # Test 6.2: Metadata completeness
    print_test("Complete metadata in response")
    try:
        _, count, metadata = TagProcessor.process_tags(["a", "b", "a"])
        
        required_fields = [
            "dedup_time_ms", "sort_time_ms", "input_count",
            "unique_count", "duplicates_removed", "input_hash", "has_duplicates"
        ]
        
        missing = [f for f in required_fields if f not in metadata]
        if not missing:
            pass_test("All metadata fields present")
        else:
            fail_test(f"Missing fields: {missing}")
    except Exception as e:
        fail_test(str(e))


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    print(f"\n{BOLD}{CYAN}")
    print("╔════════════════════════════════════════════════════════════════════╗")
    print("║                                                                    ║")
    print("║    TAG AGGREGATION SERVICE v2 - VALIDATION TEST SUITE              ║")
    print("║                                                                    ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    print(f"{RESET}\n")
    
    # Run all test categories
    test_category_idempotency()
    test_category_processing()
    test_category_performance()
    test_category_cross_process()
    test_category_options()
    test_category_metadata()
    
    # Print summary
    print(f"\n{BOLD}{CYAN}{'='*70}{RESET}")
    print(f"{BOLD}TEST SUMMARY{RESET}")
    print(f"{BOLD}{CYAN}{'='*70}{RESET}\n")
    
    print(f"Total Tests Run:    {tests_run}")
    print(f"Tests Passed:       {GREEN}{tests_passed}{RESET}")
    print(f"Tests Failed:       {RED}{tests_failed}{RESET}")
    
    if tests_failed == 0:
        print(f"\n{GREEN}{BOLD}✅ ALL TESTS PASSED{RESET}")
        print(f"\n{GREEN}Summary:{RESET}")
        print("  ✅ Core processor logic fully functional")
        print("  ✅ Idempotency guarantee validated")
        print("  ✅ Cross-process consistency verified")
        print("  ✅ Performance targets met")
        print("  ✅ All deduplication logic working")
        print("  ✅ Metadata and hashing correct\n")
        return 0
    else:
        print(f"\n{RED}{BOLD}❌ SOME TESTS FAILED{RESET}\n")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
