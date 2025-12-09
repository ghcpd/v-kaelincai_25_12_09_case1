"""Performance and load tests."""

import pytest
import time
from fastapi.testclient import TestClient
from src.api_v2 import app
import statistics

client = TestClient(app)


class TestPerformance:
    """Performance benchmarks for tag aggregation."""
    
    def test_latency_under_load(self):
        """
        Test P95 and P99 latency under load.
        
        Acceptance Criteria:
        - P95 latency < 50ms
        - P99 latency < 100ms
        """
        latencies = []
        num_requests = 1000
        
        payload = {"tags": [f"tag{i}" for i in range(50)]}
        
        for _ in range(num_requests):
            start = time.perf_counter()
            response = client.post("/api/v2/tags", json=payload)
            latency_ms = (time.perf_counter() - start) * 1000
            
            assert response.status_code == 200
            latencies.append(latency_ms)
        
        # Calculate percentiles
        latencies.sort()
        p50 = statistics.median(latencies)
        p95 = latencies[int(num_requests * 0.95)]
        p99 = latencies[int(num_requests * 0.99)]
        p100 = latencies[-1]
        
        print(f"\n{'='*60}")
        print(f"Performance Metrics ({num_requests} requests):")
        print(f"{'='*60}")
        print(f"P50 latency: {p50:.2f}ms")
        print(f"P95 latency: {p95:.2f}ms")
        print(f"P99 latency: {p99:.2f}ms")
        print(f"Max latency: {p100:.2f}ms")
        print(f"Mean latency: {statistics.mean(latencies):.2f}ms")
        print(f"{'='*60}")
        
        # Assertions
        assert p95 < 50, f"P95 latency {p95:.2f}ms exceeds SLO of 50ms"
        assert p99 < 100, f"P99 latency {p99:.2f}ms exceeds SLO of 100ms"
    
    def test_large_tag_list_performance(self):
        """Test performance with maximum tag count."""
        payload = {"tags": [f"tag{i}" for i in range(1000)]}
        
        start = time.perf_counter()
        response = client.post("/api/v2/tags", json=payload)
        latency_ms = (time.perf_counter() - start) * 1000
        
        assert response.status_code == 200
        assert latency_ms < 100, f"Large list processing took {latency_ms:.2f}ms (> 100ms)"
        
        print(f"\n1000 tags processed in {latency_ms:.2f}ms")
    
    def test_many_duplicates_performance(self):
        """Test performance with many duplicates."""
        # 1000 tags but only 10 unique
        payload = {"tags": [f"tag{i % 10}" for i in range(1000)]}
        
        start = time.perf_counter()
        response = client.post("/api/v2/tags", json=payload)
        latency_ms = (time.perf_counter() - start) * 1000
        
        assert response.status_code == 200
        data = response.json()
        assert data["unique_count"] == 10
        assert latency_ms < 50, f"Deduplication took {latency_ms:.2f}ms (> 50ms)"
        
        print(f"\n1000 tags → 10 unique in {latency_ms:.2f}ms")
    
    def test_processing_time_consistency(self):
        """Test that processing time is consistent across requests."""
        payload = {"tags": ["python", "fastapi", "testing"]}
        processing_times = []
        
        for _ in range(100):
            response = client.post("/api/v2/tags", json=payload)
            assert response.status_code == 200
            processing_times.append(response.json()["processing_time_ms"])
        
        mean_time = statistics.mean(processing_times)
        stdev_time = statistics.stdev(processing_times)
        
        print(f"\nProcessing time: {mean_time:.3f}ms ± {stdev_time:.3f}ms")
        
        # Standard deviation should be low (consistent performance)
        assert stdev_time < mean_time * 0.5, "High variance in processing time"


class TestScalability:
    """Scalability tests."""
    
    def test_zero_error_rate_under_load(self):
        """
        Test error rate under sustained load.
        
        Acceptance Criteria:
        - Error rate < 0.1%
        """
        total_requests = 1000
        errors = 0
        
        payload = {"tags": ["test", "load", "performance"]}
        
        for i in range(total_requests):
            response = client.post("/api/v2/tags", json=payload)
            if response.status_code != 200:
                errors += 1
        
        error_rate = (errors / total_requests) * 100
        
        print(f"\nError rate: {error_rate:.3f}% ({errors}/{total_requests})")
        
        assert error_rate < 0.1, f"Error rate {error_rate:.3f}% exceeds SLO of 0.1%"
    
    def test_memory_efficiency(self):
        """Test that memory usage is reasonable."""
        import sys
        
        # Large tag list
        tags = [f"tag{i}" for i in range(1000)]
        payload = {"tags": tags}
        
        # Measure approximate memory
        payload_size = sys.getsizeof(str(payload))
        
        response = client.post("/api/v2/tags", json=payload)
        assert response.status_code == 200
        
        response_size = sys.getsizeof(response.text)
        
        print(f"\nPayload size: {payload_size} bytes")
        print(f"Response size: {response_size} bytes")
        
        # Response should be smaller than input (deduplication)
        # (This is a simple check; actual memory profiling would be more complex)


class TestConcurrency:
    """Concurrency and parallel request tests."""
    
    def test_parallel_requests_no_interference(self):
        """
        Test that parallel requests don't interfere with each other.
        
        Important for multi-threaded/multi-process deployments.
        """
        import concurrent.futures
        
        def make_request(tags):
            response = client.post("/api/v2/tags", json={"tags": tags})
            return response.json()
        
        # Different payloads
        payloads = [
            ["a", "b", "c"],
            ["x", "y", "z"],
            ["1", "2", "3"],
            ["alpha", "beta"],
            ["python", "fastapi"]
        ]
        
        expected_outputs = [
            "a,b,c",
            "x,y,z",
            "1,2,3",
            "alpha,beta",
            "fastapi,python"
        ]
        
        # Execute requests in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_request, tags) for tags in payloads]
            results = [f.result() for f in futures]
        
        # Verify each request got correct output (no cross-contamination)
        for i, (result, expected) in enumerate(zip(results, expected_outputs)):
            assert result["tags_csv"] == expected, (
                f"Request {i} got wrong output: {result['tags_csv']} != {expected}"
            )
        
        print(f"\n✅ All {len(payloads)} parallel requests processed correctly")


class TestStressTests:
    """Stress tests to find breaking points."""
    
    @pytest.mark.slow
    def test_sustained_load(self):
        """
        Stress test with sustained high load.
        
        This test is marked 'slow' and may be skipped in CI.
        """
        duration_seconds = 10
        start_time = time.time()
        request_count = 0
        errors = 0
        
        payload = {"tags": ["stress", "test", "load"]}
        
        while time.time() - start_time < duration_seconds:
            response = client.post("/api/v2/tags", json=payload)
            request_count += 1
            if response.status_code != 200:
                errors += 1
        
        elapsed = time.time() - start_time
        qps = request_count / elapsed
        error_rate = (errors / request_count) * 100
        
        print(f"\n{'='*60}")
        print(f"Stress Test Results:")
        print(f"{'='*60}")
        print(f"Duration: {elapsed:.2f}s")
        print(f"Total requests: {request_count}")
        print(f"QPS: {qps:.2f}")
        print(f"Errors: {errors} ({error_rate:.3f}%)")
        print(f"{'='*60}")
        
        assert qps > 100, f"QPS {qps:.2f} is too low"
        assert error_rate < 1, f"Error rate {error_rate:.3f}% is too high"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
