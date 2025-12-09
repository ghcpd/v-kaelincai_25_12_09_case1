"""
FastAPI service for tag aggregation.

This service provides an endpoint to aggregate and deduplicate tags.
"""
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Tag Aggregation Service")


class TagRequest(BaseModel):
    """Request model for tag aggregation."""
    tags: List[str]


class TagResponse(BaseModel):
    """Response model with aggregated tags."""
    tags_csv: str
    unique_count: int


@app.post("/aggregate-tags", response_model=TagResponse)
def aggregate_tags(request: TagRequest) -> TagResponse:
    """
    Aggregate tags by deduplicating and converting to CSV format.
    
    Args:
        request: TagRequest containing list of tags
        
    Returns:
        TagResponse with comma-separated unique tags and count
        
    ⚠️ BUG: Using set for deduplication causes non-deterministic ordering
    because Python sets have unstable iteration order (PYTHONHASHSEED).
    This leads to inconsistent output for the same input across different
    requests or process instances.
    """
    # PROBLEM: Converting to set loses ordering, and set iteration is non-deterministic
    unique_tags = set(request.tags)
    
    # Converting set directly to CSV causes order instability
    tags_csv = ",".join(unique_tags)
    
    return TagResponse(
        tags_csv=tags_csv,
        unique_count=len(unique_tags)
    )


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}
