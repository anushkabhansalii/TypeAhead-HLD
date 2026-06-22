#!/usr/bin/env python3
"""
FastAPI Main Application for the Search Typeahead System.

This module provides the REST API endpoints for the typeahead system,
including:
- GET /suggest: Get search suggestions with prefix matching
- POST /search: Submit a search query (batched writes)
- GET /cache/debug: Debug cache distribution and hit/miss status
- GET /trending: Get top 10 trending searches
- GET /stats: Comprehensive system statistics
- GET /health: Health check endpoint

All endpoints include latency tracking and proper error handling.
"""

import logging
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import cache
import database
import batch_writer
import trending

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration Constants
MAX_SUGGESTIONS = 10
LATENCY_HISTORY_SIZE = 1000

# Application start time
APP_START_TIME = time.time()

# Latency tracking using deques
suggest_latencies: deque = deque(maxlen=LATENCY_HISTORY_SIZE)
search_latencies: deque = deque(maxlen=LATENCY_HISTORY_SIZE)


# Request/Response Models
class SearchRequest(BaseModel):
    """Model for search request body."""
    query: str


class SuggestionResponse(BaseModel):
    """Model for suggestion response."""
    suggestions: List[str]
    source: str
    node: Optional[str] = None
    latency_ms: float
    prefix: str
    mode: str


class SearchResponse(BaseModel):
    """Model for search response."""
    message: str
    query: str
    latency_ms: float
    batch_buffer_size: int


class TrendingItem(BaseModel):
    """Model for a trending search item."""
    query: str
    count: int
    recent_count: int
    score: int


class TrendingResponse(BaseModel):
    """Model for trending response."""
    trending: List[TrendingItem]
    window_minutes: int


class CacheDebugResponse(BaseModel):
    """Model for cache debug response."""
    prefix: str
    hash_value: str
    responsible_node: str
    ring_position: int
    cache_status: str
    cached_data: Optional[List[tuple]] = None
    cached_at: Optional[str] = None
    expires_at: Optional[str] = None
    all_nodes_distribution: Dict[str, int]


class HealthResponse(BaseModel):
    """Model for health check response."""
    status: str
    database: str
    uptime_seconds: float


def compute_percentile(latencies: deque, percentile: float) -> float:
    """
    Compute a percentile value from a list of latencies.

    Args:
        latencies: Deque of latency values in milliseconds.
        percentile: Percentile to compute (e.g., 50, 95, 99).

    Returns:
        The latency value at the given percentile.
    """
    if not latencies:
        return 0.0

    sorted_latencies = sorted(latencies)
    index = int(len(sorted_latencies) * percentile / 100)
    index = min(index, len(sorted_latencies) - 1)
    return round(sorted_latencies[index], 2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.

    Handles:
    - Starting the background flush thread
    - Starting the trending engine cleanup
    - Final flush on shutdown
    """
    # Startup
    logger.info("Starting Search Typeahead System...")

    # Initialize database if needed
    if not database.health_check():
        logger.warning("Database not found. Initializing...")
        database.init_database()

    # Start the batch writer background flush thread
    bw = batch_writer.get_batch_writer()
    bw.start_background_flush()
    logger.info("Batch writer background flush started")

    # Initialize trending engine
    trending.get_trending_engine()
    logger.info("Trending engine initialized")

    logger.info("Application started successfully")

    yield

    # Shutdown
    logger.info("Shutting down Search Typeahead System...")

    # Stop batch writer and perform final flush
    bw.stop_background_flush()
    logger.info("Batch writer stopped, final flush completed")


# Create FastAPI app with lifespan
app = FastAPI(
    title="Search Typeahead System",
    description="A production-quality search typeahead system with consistent hashing cache",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for all origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/suggest", response_model=SuggestionResponse)
async def suggest(
    q: str = Query(..., description="Search prefix", min_length=1),
    mode: str = Query("trending", description="Ranking mode: basic or trending")
):
    """
    Get search suggestions for a prefix.

    This endpoint:
    1. Validates and normalizes the prefix
    2. Checks cache using consistent hashing
    3. On cache miss, queries the database
    4. Applies trending ranking if requested
    5. Returns suggestions with metadata

    Args:
        q: The search prefix.
        mode: Ranking mode - "basic" (count only) or "trending" (time-weighted).

    Returns:
        SuggestionResponse with suggestions and metadata.
    """
    start_time = time.perf_counter()

    # Normalize the prefix
    prefix = q.strip().lower()

    # Edge case: empty or whitespace
    if not prefix:
        return SuggestionResponse(
            suggestions=[],
            source="empty_input",
            latency_ms=0.0,
            prefix="",
            mode=mode
        )

    # Edge case: very long prefix
    if len(prefix) > 100:
        return SuggestionResponse(
            suggestions=[],
            source="invalid_input",
            latency_ms=0.0,
            prefix=prefix[:100],
            mode=mode
        )

    # Get cache instance
    cache_instance = cache.get_cache()

    # Try cache first
    cached_result = cache_instance.cache_get(prefix)

    if cached_result is not None:
        # Cache hit
        node = cache_instance.get_node(prefix)

        # Apply trending ranking if needed (even for cache hits)
        if mode == "trending":
            trending_engine = trending.get_trending_engine()
            ranked = trending_engine.rank_suggestions(cached_result, mode)
            suggestions = [q for q, _ in ranked[:MAX_SUGGESTIONS]]
        else:
            suggestions = [q for q, _ in cached_result[:MAX_SUGGESTIONS]]

        latency_ms = (time.perf_counter() - start_time) * 1000
        suggest_latencies.append(latency_ms)

        return SuggestionResponse(
            suggestions=suggestions,
            source="cache",
            node=node,
            latency_ms=round(latency_ms, 2),
            prefix=prefix,
            mode=mode
        )

    # Cache miss - query database
    node = cache_instance.get_node(prefix)
    db_results = database.get_suggestions(prefix, limit=50)

    # Determine which node is responsible
    node_name = cache_instance.get_node(prefix)

    if db_results:
        # Apply ranking
        trending_engine = trending.get_trending_engine()
        ranked = trending_engine.rank_suggestions(db_results, mode)

        # Take top MAX_SUGGESTIONS
        top_suggestions = ranked[:MAX_SUGGESTIONS]

        # Store in cache
        cache_instance.cache_set(prefix, db_results)

        suggestions = [q for q, _ in top_suggestions]
    else:
        suggestions = []

    latency_ms = (time.perf_counter() - start_time) * 1000
    suggest_latencies.append(latency_ms)

    return SuggestionResponse(
        suggestions=suggestions,
        source="database",
        node=node_name,
        latency_ms=round(latency_ms, 2),
        prefix=prefix,
        mode=mode
    )


@app.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    """
    Submit a search query.

    This endpoint:
    1. Validates the query
    2. Adds to batch buffer (not direct DB write)
    3. Records in trending engine
    4. Invalidates cache for all prefixes

    Args:
        request: SearchRequest with the query.

    Returns:
        SearchResponse with confirmation and metadata.

    Raises:
        HTTPException: If query is empty or invalid.
    """
    start_time = time.perf_counter()

    # Validate query
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    # Normalize the query
    query = request.query.strip().lower()

    # Limit query length
    if len(query) > 200:
        query = query[:200]

    # Add to batch buffer
    bw = batch_writer.get_batch_writer()
    buffer_size = bw.add_search(query)

    # Add to trending engine
    trending_engine = trending.get_trending_engine()
    trending_engine.add_search(query)

    # Invalidate cache for all prefixes of this query
    cache_instance = cache.get_cache()
    cache_instance.cache_invalidate_all_prefixes_of(query)

    latency_ms = (time.perf_counter() - start_time) * 1000
    search_latencies.append(latency_ms)

    logger.info(f"Search submitted: '{query}' (buffer size: {buffer_size})")

    return SearchResponse(
        message="Searched",
        query=query,
        latency_ms=round(latency_ms, 2),
        batch_buffer_size=buffer_size
    )


@app.get("/cache/debug")
async def cache_debug(prefix: str = Query(..., description="Prefix to debug")):
    """
    Get debug information for cache distribution.

    Shows which node owns a prefix, cache status, and distribution across nodes.

    Args:
        prefix: The prefix to debug.

    Returns:
        CacheDebugResponse with detailed cache information.
    """
    normalized_prefix = prefix.strip().lower()

    if not normalized_prefix:
        raise HTTPException(status_code=400, detail="Prefix cannot be empty")

    cache_instance = cache.get_cache()
    debug_info = cache_instance.get_debug_info(normalized_prefix)

    return debug_info


@app.get("/trending", response_model=TrendingResponse)
async def get_trending():
    """
    Get the top 10 trending searches globally.

    Returns:
        TrendingResponse with list of trending searches.
    """
    trending_engine = trending.get_trending_engine()
    trending_list = trending_engine.get_trending_top10()

    items = [
        TrendingItem(
            query=item['query'],
            count=item['count'],
            recent_count=item['recent_count'],
            score=item['score']
        )
        for item in trending_list
    ]

    return TrendingResponse(
        trending=items,
        window_minutes=trending_engine.window_minutes
    )


@app.get("/stats")
async def get_stats():
    """
    Get comprehensive system statistics.

    Returns:
        Dictionary with cache, batch writer, database, and latency statistics.
    """
    # Cache stats
    cache_instance = cache.get_cache()
    cache_stats = cache_instance.get_stats()

    # Batch writer stats
    bw = batch_writer.get_batch_writer()
    batch_stats = bw.get_stats()

    # Database stats
    db_stats = database.get_database_stats()

    # Latency stats
    latency_stats = {
        "suggest_p50_ms": compute_percentile(suggest_latencies, 50),
        "suggest_p95_ms": compute_percentile(suggest_latencies, 95),
        "suggest_p99_ms": compute_percentile(suggest_latencies, 99),
        "search_p50_ms": compute_percentile(search_latencies, 50),
        "search_p95_ms": compute_percentile(search_latencies, 95),
        "suggest_total_requests": len(suggest_latencies),
        "search_total_requests": len(search_latencies)
    }

    return {
        "cache": {
            "total_hits": cache_stats['total_hits'],
            "total_misses": cache_stats['total_misses'],
            "hit_rate_percent": cache_stats['hit_rate_percent'],
            "per_node": cache_stats['per_node']
        },
        "batch_writer": {
            "total_searches_received": batch_stats['total_searches_received'],
            "total_db_writes": batch_stats['total_db_writes'],
            "write_reduction_ratio": batch_stats['write_reduction_ratio'],
            "total_flushes": batch_stats['total_flushes'],
            "current_buffer_size": batch_stats['current_buffer_size']
        },
        "database": db_stats,
        "latency": latency_stats
    }


@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Health check endpoint.

    Returns:
        HealthResponse with status and uptime.
    """
    db_status = "connected" if database.health_check() else "disconnected"
    uptime = time.time() - APP_START_TIME

    return HealthResponse(
        status="ok",
        database=db_status,
        uptime_seconds=round(uptime, 2)
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)