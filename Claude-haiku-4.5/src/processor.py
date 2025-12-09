"""Core tag processing logic with deterministic guarantees."""

from typing import List, Set, Optional
from .models import TagRequest, TagOptions, SortOrder, DedupeMode
import hashlib


class TagProcessor:
    """
    Deterministic tag processing engine.
    
    Guarantees:
    - Same input always produces same output (idempotency)
    - Order-independent (["a", "b"] == ["b", "a"])
    - Process-independent (works across different PYTHONHASHSEED values)
    """
    
    @staticmethod
    def process_tags(tags: List[str], options: Optional[TagOptions] = None) -> tuple[str, int, dict]:
        """
        Process tags with deduplication and deterministic ordering.
        
        Args:
            tags: List of tag strings
            options: Processing options (sort order, deduplication mode)
            
        Returns:
            Tuple of (csv_string, unique_count, metadata_dict)
            
        Examples:
            >>> TagProcessor.process_tags(["b", "a", "c"])
            ("a,b,c", 3, {...})
            
            >>> TagProcessor.process_tags(["b", "a", "a"])
            ("a,b", 2, {...})
        """
        if options is None:
            options = TagOptions()
        
        # Performance tracking
        import time
        start_dedup = time.perf_counter()
        
        # Step 1: Deduplication
        if options.dedupe_mode == DedupeMode.CASE_INSENSITIVE:
            # Preserve original case of first occurrence
            seen_lower = {}
            unique_tags_list = []
            for tag in tags:
                lower = tag.lower()
                if lower not in seen_lower:
                    seen_lower[lower] = tag
                    unique_tags_list.append(tag)
            unique_tags: Set[str] = set(unique_tags_list)
        else:
            unique_tags = set(tags)
        
        dedup_time = (time.perf_counter() - start_dedup) * 1000
        
        # Step 2: Deterministic ordering (CRITICAL FIX)
        start_sort = time.perf_counter()
        sorted_tags = sorted(
            unique_tags,
            key=lambda x: x.lower() if not options.case_sensitive else x,
            reverse=(options.sort_order == SortOrder.DESC)
        )
        sort_time = (time.perf_counter() - start_sort) * 1000
        
        # Step 3: Stable serialization
        tags_csv = ",".join(sorted_tags)
        
        # Metadata for observability
        metadata = {
            "dedup_time_ms": round(dedup_time, 3),
            "sort_time_ms": round(sort_time, 3),
            "input_count": len(tags),
            "unique_count": len(unique_tags),
            "duplicates_removed": len(tags) - len(unique_tags),
            "input_hash": TagProcessor._hash_input(tags),
            "has_duplicates": len(tags) != len(unique_tags)
        }
        
        return tags_csv, len(unique_tags), metadata
    
    @staticmethod
    def _hash_input(tags: List[str]) -> str:
        """
        Generate deterministic hash of input tags.
        
        Used for:
        - Cache key generation
        - Audit trail
        - Duplicate request detection
        
        Args:
            tags: List of tags
            
        Returns:
            SHA256 hash (first 16 chars)
        """
        # Sort before hashing to make hash order-independent
        sorted_input = ",".join(sorted(tags))
        return hashlib.sha256(sorted_input.encode()).hexdigest()[:16]
    
    @staticmethod
    def validate_idempotency(tags: List[str], expected_output: str) -> bool:
        """
        Validate that processing produces expected output.
        
        Used in tests to verify idempotency guarantee.
        
        Args:
            tags: Input tags
            expected_output: Expected CSV output
            
        Returns:
            True if output matches expected
        """
        actual_output, _, _ = TagProcessor.process_tags(tags)
        return actual_output == expected_output
