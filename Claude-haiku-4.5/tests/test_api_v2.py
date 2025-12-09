"""Unit tests for Tag Aggregation Service v2."""

import pytest
from fastapi.testclient import TestClient
from src.api_v2 import app
import json
import os

client = TestClient(app)


class TestAPIv2Basic:
    """Basic functionality tests."""
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "2.0.0"
        assert "uptime_seconds" in data
    
    def test_root_endpoint(self):
        """Test root information endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "Tag Aggregation Service"
        assert data["version"] == "2.0.0"
    
    def test_readiness_probe(self):
        """Test Kubernetes readiness probe."""
        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"
    
    def test_liveness_probe(self):
        """Test Kubernetes liveness probe."""
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"


class TestTagAggregation:
    """Core tag aggregation functionality tests."""
    
    def test_basic_deduplication(self):
        """Test basic deduplication works correctly."""
        response = client.post("/api/v2/tags", json={
            "tags": ["python", "python", "fastapi", "testing", "fastapi"]
        })
        assert response.status_code == 200
        data = response.json()
        
        assert data["tags_csv"] == "fastapi,python,testing"
        assert data["unique_count"] == 3
        assert "request_id" in data
        assert data["processing_time_ms"] > 0
    
    def test_empty_tags_list(self):
        """Test handling of empty tags list."""
        response = client.post("/api/v2/tags", json={"tags": []})
        assert response.status_code == 200
        data = response.json()
        
        assert data["tags_csv"] == ""
        assert data["unique_count"] == 0
    
    def test_single_tag(self):
        """Test handling of single tag."""
        response = client.post("/api/v2/tags", json={"tags": ["solo"]})
        assert response.status_code == 200
        data = response.json()
        
        assert data["tags_csv"] == "solo"
        assert data["unique_count"] == 1
    
    def test_all_duplicates(self):
        """Test when all tags are identical."""
        response = client.post("/api/v2/tags", json={
            "tags": ["same", "same", "same", "same"]
        })
        assert response.status_code == 200
        data = response.json()
        
        assert data["tags_csv"] == "same"
        assert data["unique_count"] == 1


class TestIdempotency:
    """
    Critical idempotency tests.
    
    These tests verify the main fix: deterministic output regardless of
    input order, process instance, or PYTHONHASHSEED value.
    """
    
    def test_identical_requests_produce_identical_output(self):
        """
        Test that identical requests produce identical responses.
        
        ✅ EXPECTED TO PASS (v2 fix)
        This test FAILED in v1 due to set ordering instability.
        """
        request_payload = {
            "tags": ["python", "fastapi", "testing", "bug", "set", "order"]
        }
        
        # Make multiple requests with identical input
        responses = []
        for _ in range(10):
            response = client.post("/api/v2/tags", json=request_payload)
            assert response.status_code == 200
            responses.append(response.json())
        
        # All responses should have identical tags_csv
        first_response = responses[0]
        for i, response in enumerate(responses[1:], 1):
            assert response["tags_csv"] == first_response["tags_csv"], (
                f"Response {i} differs from first response:\n"
                f"  First:  {first_response['tags_csv']}\n"
                f"  Current: {response['tags_csv']}"
            )
            # Request IDs should be different
            assert response["request_id"] != first_response["request_id"]
    
    def test_order_independent_output(self):
        """
        Test that input order doesn't affect output.
        
        ✅ EXPECTED TO PASS (v2 fix)
        Different input orders should produce same output.
        """
        # Same tags, different orders
        payloads = [
            {"tags": ["a", "b", "c", "d"]},
            {"tags": ["d", "c", "b", "a"]},
            {"tags": ["b", "d", "a", "c"]},
            {"tags": ["c", "a", "d", "b"]}
        ]
        
        outputs = []
        for payload in payloads:
            response = client.post("/api/v2/tags", json=payload)
            assert response.status_code == 200
            outputs.append(response.json()["tags_csv"])
        
        # All outputs should be identical (alphabetically sorted)
        expected = "a,b,c,d"
        for output in outputs:
            assert output == expected, f"Expected '{expected}', got '{output}'"
    
    def test_snapshot_consistency(self):
        """
        Test that output matches expected snapshot.
        
        ✅ EXPECTED TO PASS (v2 fix)
        This test FAILED in v1 due to non-deterministic output.
        """
        test_cases = [
            (["api", "backend", "service"], "api,backend,service"),
            (["z", "a", "m"], "a,m,z"),
            (["3", "1", "2"], "1,2,3")
        ]
        
        for tags, expected_csv in test_cases:
            response = client.post("/api/v2/tags", json={"tags": tags})
            assert response.status_code == 200
            data = response.json()
            assert data["tags_csv"] == expected_csv


class TestDataDrivenTests:
    """Data-driven tests using test_data.json."""
    
    @pytest.fixture
    def test_data(self):
        """Load test data from JSON file."""
        test_file = os.path.join("data", "test_data.json")
        with open(test_file) as f:
            return json.load(f)
    
    def test_all_canonical_cases(self, test_data):
        """Run all canonical test cases from test_data.json."""
        for case in test_data["test_cases"]:
            print(f"\nTesting: {case['id']} - {case['name']}")
            
            response = client.post("/api/v2/tags", json=case["input"])
            assert response.status_code == 200, f"Failed for {case['id']}"
            
            data = response.json()
            assert data["tags_csv"] == case["expected"]["tags_csv"], (
                f"{case['id']} failed:\n"
                f"  Expected: {case['expected']['tags_csv']}\n"
                f"  Got:      {data['tags_csv']}"
            )
            assert data["unique_count"] == case["expected"]["unique_count"]


class TestValidation:
    """Input validation tests."""
    
    def test_exceeds_maximum_tag_count(self):
        """Test that requests with > 1000 tags are rejected."""
        response = client.post("/api/v2/tags", json={
            "tags": [f"tag{i}" for i in range(1001)]
        })
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "validation_error"
        assert "request_id" in data
    
    def test_tag_exceeds_maximum_length(self):
        """Test that tags > 100 characters are rejected."""
        long_tag = "x" * 101
        response = client.post("/api/v2/tags", json={"tags": [long_tag]})
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "validation_error"
        assert "100 characters" in data["message"]
    
    def test_empty_string_tag_rejected(self):
        """Test that empty string tags are rejected."""
        response = client.post("/api/v2/tags", json={"tags": ["valid", "", "also_valid"]})
        assert response.status_code == 400
        data = response.json()
        assert data["error"] == "validation_error"
    
    def test_valid_at_boundary_limits(self):
        """Test that values at exact limits are accepted."""
        # Exactly 1000 tags (at limit)
        response = client.post("/api/v2/tags", json={
            "tags": [f"tag{i}" for i in range(1000)]
        })
        assert response.status_code == 200
        
        # Exactly 100 character tag (at limit)
        response = client.post("/api/v2/tags", json={
            "tags": ["x" * 100]
        })
        assert response.status_code == 200


class TestResponseHeaders:
    """Test response headers."""
    
    def test_request_id_in_headers(self):
        """Test that X-Request-ID header is present."""
        response = client.post("/api/v2/tags", json={"tags": ["test"]})
        assert "X-Request-ID" in response.headers
        assert len(response.headers["X-Request-ID"]) == 36  # UUID format
    
    def test_processing_time_in_headers(self):
        """Test that X-Processing-Time header is present."""
        response = client.post("/api/v2/tags", json={"tags": ["test"]})
        assert "X-Processing-Time" in response.headers
        assert response.headers["X-Processing-Time"].endswith("s")


class TestLegacyV1Compatibility:
    """Test backward compatibility with v1 endpoint."""
    
    def test_v1_endpoint_still_works(self):
        """Test that legacy /aggregate-tags endpoint still works."""
        response = client.post("/aggregate-tags", json={
            "tags": ["python", "fastapi"]
        })
        assert response.status_code == 200
        data = response.json()
        assert "tags_csv" in data
        assert "unique_count" in data
    
    def test_v1_produces_same_output_as_v2(self):
        """Test that v1 and v2 endpoints produce identical output."""
        payload = {"tags": ["z", "a", "m", "z"]}
        
        v1_response = client.post("/aggregate-tags", json=payload)
        v2_response = client.post("/api/v2/tags", json=payload)
        
        assert v1_response.status_code == 200
        assert v2_response.status_code == 200
        
        v1_data = v1_response.json()
        v2_data = v2_response.json()
        
        # Output should be identical
        assert v1_data["tags_csv"] == v2_data["tags_csv"]
        assert v1_data["unique_count"] == v2_data["unique_count"]
