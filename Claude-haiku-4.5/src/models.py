"""Pydantic models with comprehensive validation."""

from pydantic import BaseModel, Field, validator
from typing import List, Optional
from enum import Enum


class SortOrder(str, Enum):
    """Sort order options."""
    ASC = "asc"
    DESC = "desc"


class DedupeMode(str, Enum):
    """Deduplication mode options."""
    EXACT = "exact"
    CASE_INSENSITIVE = "case_insensitive"


class TagOptions(BaseModel):
    """Optional configuration for tag processing."""
    sort_order: SortOrder = Field(default=SortOrder.ASC, description="Sort order (asc/desc)")
    case_sensitive: bool = Field(default=True, description="Case-sensitive deduplication")
    dedupe_mode: DedupeMode = Field(default=DedupeMode.EXACT, description="Deduplication strategy")


class TagRequest(BaseModel):
    """Request model for tag aggregation with validation."""
    
    tags: List[str] = Field(
        ..., 
        min_length=0, 
        max_length=1000,
        description="List of tags to aggregate (0-1000 elements)"
    )
    options: Optional[TagOptions] = Field(
        default=None,
        description="Optional processing configuration"
    )
    
    @validator('tags')
    def validate_tags(cls, v):
        """Validate individual tag constraints."""
        if not all(isinstance(tag, str) for tag in v):
            raise ValueError("All tags must be strings")
        
        for i, tag in enumerate(v):
            if len(tag) > 100:
                raise ValueError(f"Tag at index {i} exceeds 100 characters: '{tag[:50]}...'")
            if len(tag) == 0:
                raise ValueError(f"Empty tag at index {i} is not allowed")
        
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "tags": ["python", "fastapi", "testing"],
                "options": {
                    "sort_order": "asc",
                    "case_sensitive": True,
                    "dedupe_mode": "exact"
                }
            }
        }


class TagResponse(BaseModel):
    """Response model with deterministic output."""
    
    tags_csv: str = Field(..., description="Comma-separated unique tags (sorted)")
    unique_count: int = Field(..., description="Number of unique tags")
    request_id: str = Field(..., description="Unique request identifier")
    processing_time_ms: float = Field(..., description="Processing duration in milliseconds")
    
    class Config:
        schema_extra = {
            "example": {
                "tags_csv": "fastapi,python,testing",
                "unique_count": 3,
                "request_id": "550e8400-e29b-41d4-a716-446655440000",
                "processing_time_ms": 1.23
            }
        }


class ErrorDetail(BaseModel):
    """Detailed error information."""
    field: Optional[str] = None
    constraint: Optional[str] = None
    value: Optional[str] = None


class ErrorResponse(BaseModel):
    """Standardized error response."""
    
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    request_id: str = Field(..., description="Request identifier for debugging")
    details: Optional[ErrorDetail] = Field(None, description="Additional error context")
    
    class Config:
        schema_extra = {
            "example": {
                "error": "validation_error",
                "message": "tags list exceeds maximum length of 1000",
                "request_id": "550e8400-e29b-41d4-a716-446655440000",
                "details": {
                    "field": "tags",
                    "constraint": "max_length",
                    "value": "1001"
                }
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: str = Field(..., description="Service health status")
    version: str = Field(..., description="Service version")
    uptime_seconds: float = Field(..., description="Service uptime")
    
    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "version": "2.0.0",
                "uptime_seconds": 3600.5
            }
        }
