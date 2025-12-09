"""
Unit tests for tag aggregation service.

These tests demonstrate the non-deterministic behavior caused by set ordering.
"""
import pytest
from fastapi.testclient import TestClient
from src.api import app

client = TestClient(app)


class TestTagAggregation:
    """Test suite for tag aggregation endpoint."""
    
    def test_identical_requests_produce_identical_output(self):
        """
        Test that identical requests produce identical responses.
        
        ❌ EXPECTED TO FAIL: Due to set ordering instability, the tags_csv
        field may have different ordering across multiple requests even with
        identical input.
        """
        request_payload = {
            "tags": ["python", "fastapi", "testing", "bug", "set", "order"]
        }
        
        # Make multiple requests with identical input
        responses = []
        for _ in range(5):
            response = client.post("/aggregate-tags", json=request_payload)
            assert response.status_code == 200
            responses.append(response.json())
        
        # All responses should be identical
        first_response = responses[0]
        for response in responses[1:]:
            assert response["tags_csv"] == first_response["tags_csv"], (
                f"Expected identical output but got:\n"
                f"  First:  {first_response['tags_csv']}\n"
                f"  Current: {response['tags_csv']}"
            )
    
    def test_repeated_calls_maintain_consistent_snapshot(self):
        """
        Test that the output matches a snapshot (contract testing scenario).
        
        ❌ EXPECTED TO FAIL: The actual output order is non-deterministic,
        so it may not match the expected snapshot consistently.
        """
        request_payload = {
            "tags": ["api", "backend", "service", "aggregation"]
        }
        
        # Expected snapshot (what we got in one run)
        expected_csv = "aggregation,api,backend,service"
        
        # Multiple calls should all match the snapshot
        for i in range(3):
            response = client.post("/aggregate-tags", json=request_payload)
            assert response.status_code == 200
            data = response.json()
            
            assert data["tags_csv"] == expected_csv, (
                f"Snapshot mismatch on attempt {i+1}:\n"
                f"  Expected: {expected_csv}\n"
                f"  Actual:   {data['tags_csv']}"
            )
    
    def test_cross_process_consistency(self):
        """
        Simulate cross-process/cross-instance behavior by running test multiple times.
        
        ❌ EXPECTED TO FAIL: When run with different PYTHONHASHSEED values
        (different process instances), the output order will vary.
        
        To reproduce: Run this test multiple times with:
            PYTHONHASHSEED=0 pytest tests/test_api.py::TestTagAggregation::test_cross_process_consistency
            PYTHONHASHSEED=1 pytest tests/test_api.py::TestTagAggregation::test_cross_process_consistency
        """
        request_payload = {
            "tags": ["database", "cache", "queue", "storage", "config"]
        }
        
        response = client.post("/aggregate-tags", json=request_payload)
        assert response.status_code == 200
        data = response.json()
        
        # Store first result as baseline
        baseline_csv = "cache,config,database,queue,storage"  # alphabetically sorted expectation
        
        assert data["tags_csv"] == baseline_csv, (
            f"Output doesn't match expected stable order:\n"
            f"  Expected: {baseline_csv}\n"
            f"  Actual:   {data['tags_csv']}\n"
            f"  Note: Run with different PYTHONHASHSEED values to see variation"
        )
    
    def test_deduplication_works_correctly(self):
        """
        Test that deduplication itself works (this test should PASS).
        
        ✅ EXPECTED TO PASS: Deduplication logic is correct, only ordering is broken.
        """
        request_payload = {
            "tags": ["python", "python", "fastapi", "python", "testing", "fastapi"]
        }
        
        response = client.post("/aggregate-tags", json=request_payload)
        assert response.status_code == 200
        data = response.json()
        
        # Should have exactly 3 unique tags
        assert data["unique_count"] == 3
        
        # All unique tags should be present (order doesn't matter for this test)
        tags_set = set(data["tags_csv"].split(","))
        assert tags_set == {"python", "fastapi", "testing"}


class TestHealthCheck:
    """Test health check endpoint."""
    
    def test_health_endpoint(self):
        """Test that health check returns healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}
