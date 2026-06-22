#!/usr/bin/env python3
"""
Test and Demo Script for the Search Typeahead System.

This script demonstrates the full functionality of the typeahead system
including:
- Suggestion queries with different prefixes
- Search submissions and batch writing
- Cache hit rate improvement after warmup
- Trending vs basic mode differences
- Write reduction ratio calculation

Usage:
    python test_demo.py

Prerequisites:
    - The FastAPI server must be running (uvicorn main:app --port 8000)
    - The database must be populated (python load_dataset.py)
"""

import json
import time
from typing import Dict, List, Optional

import requests

# Configuration
API_BASE = "http://localhost:8000"
TEST_PREFIXES = [
    "iph", "jav", "pyt", "goog", "amaz",
    "netf", "face", "twit", "inst", "you",
    "micr", "appl", "sams", "best", "how",
    "what", "why", "wher", "when", "rest"
]


def print_separator(title: str = "") -> None:
    """Print a section separator."""
    print("\n" + "=" * 60)
    if title:
        print(title)
        print("=" * 60)


def print_json(data: Dict) -> None:
    """Print JSON data in a formatted way."""
    print(json.dumps(data, indent=2))


def get_suggestions(prefix: str, mode: str = "trending") -> Optional[Dict]:
    """
    Get suggestions for a prefix.

    Args:
        prefix: Search prefix.
        mode: Ranking mode ("basic" or "trending").

    Returns:
        Response data or None on error.
    """
    try:
        response = requests.get(
            f"{API_BASE}/suggest",
            params={"q": prefix, "mode": mode}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error getting suggestions: {e}")
        return None


def submit_search(query: str) -> Optional[Dict]:
    """
    Submit a search query.

    Args:
        query: Search query to submit.

    Returns:
        Response data or None on error.
    """
    try:
        response = requests.post(
            f"{API_BASE}/search",
            json={"query": query}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error submitting search: {e}")
        return None


def get_stats() -> Optional[Dict]:
    """Get system statistics."""
    try:
        response = requests.get(f"{API_BASE}/stats")
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error getting stats: {e}")
        return None


def get_trending() -> Optional[Dict]:
    """Get trending searches."""
    try:
        response = requests.get(f"{API_BASE}/trending")
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error getting trending: {e}")
        return None


def get_cache_debug(prefix: str) -> Optional[Dict]:
    """Get cache debug info for a prefix."""
    try:
        response = requests.get(
            f"{API_BASE}/cache/debug",
            params={"prefix": prefix}
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error getting cache debug: {e}")
        return None


def test_suggestions(prefixes: List[str]) -> None:
    """
    Test the suggestion endpoint with multiple prefixes.

    Args:
        prefixes: List of prefixes to test.
    """
    print_separator("TESTING SUGGESTIONS")

    for prefix in prefixes:
        data = get_suggestions(prefix)
        if data:
            print(f"\nPrefix: '{prefix}'")
            print(f"  Source: {data['source']} ({data['node']})")
            print(f"  Latency: {data['latency_ms']}ms")
            print(f"  Suggestions ({len(data['suggestions'])}):")
            for i, suggestion in enumerate(data['suggestions'][:5], 1):
                print(f"    {i}. {suggestion}")


def test_search_submissions(count: int = 100) -> None:
    """
    Test the search submission endpoint.

    Args:
        count: Number of searches to submit.
    """
    print_separator(f"SUBMITTING {count} SEARCHES")

    # Sample queries to submit
    queries = [
        "iphone 15", "python tutorial", "javascript course",
        "google maps", "amazon prime", "netflix movies",
        "best laptop 2024", "how to tie a tie", "weather today",
        "restaurants near me"
    ]

    for i in range(count):
        query = queries[i % len(queries)]
        data = submit_search(query)
        if data and (i + 1) % 20 == 0:
            print(f"  Submitted {i + 1} / {count} searches...")

    print(f"\nCompleted {count} search submissions.")


def test_cache_debug() -> None:
    """
    Test the cache debug endpoint with various prefixes.
    """
    print_separator("CACHE DEBUG INFO")

    test_prefixes = ["iph", "jav", "pyt", "newtre", "goog"]

    for prefix in test_prefixes:
        data = get_cache_debug(prefix)
        if data:
            print(f"\nPrefix: '{data['prefix']}'")
            print(f"  Hash: {data['hash_value']}")
            print(f"  Responsible Node: {data['responsible_node']}")
            print(f"  Cache Status: {data['cache_status']}")
            if data['cached_at']:
                print(f"  Cached At: {data['cached_at']}")
                print(f"  Expires At: {data['expires_at']}")


def test_trending_vs_basic() -> None:
    """
    Demonstrate the difference between trending and basic modes.
    """
    print_separator("TRENDING VS BASIC MODE DEMO")

    # First, submit many searches for a "trending" query
    trending_query = "newtrend"
    print(f"\nSubmitting 50 searches for '{trending_query}'...")

    for i in range(50):
        submit_search(trending_query)

    # Give the batch writer a moment to process
    time.sleep(1)

    # Now test with both modes
    prefix = "newt"

    print(f"\n--- Suggestions for '{prefix}' ---")

    # Basic mode
    print("\nBASIC MODE (sorted by total count):")
    basic_data = get_suggestions(prefix, mode="basic")
    if basic_data:
        for i, suggestion in enumerate(basic_data['suggestions'][:5], 1):
            print(f"  {i}. {suggestion}")

    # Trending mode
    print("\nTRENDING MODE (sorted by trending score):")
    trending_data = get_suggestions(prefix, mode="trending")
    if trending_data:
        for i, suggestion in enumerate(trending_data['suggestions'][:5], 1):
            print(f"  {i}. {suggestion}")

    print("\nNote: In trending mode, 'newtrend' should rank higher due to")
    print("the recency boost from the 50 searches we just submitted.")


def test_write_reduction() -> None:
    """
    Demonstrate the write reduction ratio.
    """
    print_separator("WRITE REDUCTION DEMO")

    stats = get_stats()
    if stats:
        total_searches = stats['batch_writer']['total_searches_received']
        total_writes = stats['batch_writer']['total_db_writes']
        ratio = stats['batch_writer']['write_reduction_ratio']

        print(f"\nTotal Searches Received: {total_searches:,}")
        print(f"Total DB Writes: {total_writes:,}")
        print(f"Write Reduction Ratio: {ratio}x")

        if total_searches > 0:
            reduction_percent = (1 - total_writes / total_searches) * 100
            print(f"Reduction Percentage: {reduction_percent:.1f}%")

            print(f"\nExplanation: Instead of {total_searches:,} individual")
            print(f"database writes, we only performed {total_writes:,} writes")
            print(f"by batching updates together.")


def test_trending_endpoint() -> None:
    """
    Test the trending endpoint.
    """
    print_separator("TOP 10 TRENDING SEARCHES")

    data = get_trending()
    if data:
        print(f"\nWindow: Last {data['window_minutes']} minutes\n")
        for i, item in enumerate(data['trending'], 1):
            print(f"  {i:2d}. {item['query']:<35} "
                  f"count: {item['count']:>8,} | "
                  f"recent: {item['recent_count']:>3} | "
                  f"score: {item['score']:>10,}")


def test_stats() -> None:
    """
    Test the stats endpoint and display comprehensive statistics.
    """
    print_separator("SYSTEM STATISTICS")

    stats = get_stats()
    if stats:
        # Cache stats
        print("\n--- CACHE ---")
        print(f"Total Hits: {stats['cache']['total_hits']:,}")
        print(f"Total Misses: {stats['cache']['total_misses']:,}")
        print(f"Hit Rate: {stats['cache']['hit_rate_percent']}%")

        print("\nPer-Node Stats:")
        for node, node_stats in stats['cache']['per_node'].items():
            print(f"  {node}: {node_stats['hits']} hits, {node_stats['misses']} misses, {node_stats['entries']} entries")

        # Batch writer stats
        print("\n--- BATCH WRITER ---")
        print(f"Total Searches Received: {stats['batch_writer']['total_searches_received']:,}")
        print(f"Total DB Writes: {stats['batch_writer']['total_db_writes']:,}")
        print(f"Write Reduction Ratio: {stats['batch_writer']['write_reduction_ratio']}x")
        print(f"Total Flushes: {stats['batch_writer']['total_flushes']:,}")
        print(f"Current Buffer Size: {stats['batch_writer']['current_buffer_size']:,}")

        # Database stats
        print("\n--- DATABASE ---")
        print(f"Total Queries: {stats['database']['total_queries']:,}")
        print(f"Total Searches All Time: {stats['database']['total_searches_all_time']:,}")

        # Latency stats
        print("\n--- LATENCY ---")
        print(f"Suggest p50: {stats['latency']['suggest_p50_ms']}ms")
        print(f"Suggest p95: {stats['latency']['suggest_p95_ms']}ms")
        print(f"Suggest p99: {stats['latency']['suggest_p99_ms']}ms")
        print(f"Search p50: {stats['latency']['search_p50_ms']}ms")
        print(f"Search p95: {stats['latency']['search_p95_ms']}ms")


def main() -> None:
    """Main test function."""
    print("=" * 60)
    print("SEARCH TYPEAHEAD SYSTEM - TEST & DEMO")
    print("=" * 60)

    # Check if server is running
    try:
        response = requests.get(f"{API_BASE}/health")
        if response.status_code != 200:
            print("Error: Server is not healthy")
            return
        print(f"\nServer is running: {response.json()}")
    except Exception as e:
        print(f"Error: Cannot connect to server at {API_BASE}")
        print(f"Make sure to run: uvicorn main:app --port 8000")
        return

    # Test 1: Send 20 different prefix queries
    print("\n[1] Testing suggestions with 20 different prefixes...")
    test_suggestions(TEST_PREFIXES)

    # Test 2: Send 100 search submissions
    print("\n[2] Submitting 100 searches...")
    test_search_submissions(100)

    # Test 3: Send 20 more prefix queries (should show higher cache hit rate)
    print("\n[3] Testing suggestions again (should show higher cache hit rate)...")
    test_suggestions(TEST_PREFIXES[:10])

    # Test 4: Print stats
    test_stats()

    # Test 5: Print cache debug for 5 prefixes
    test_cache_debug()

    # Test 6: Demonstrate trending vs basic mode
    test_trending_vs_basic()

    # Test 7: Show write reduction
    test_write_reduction()

    # Test 8: Show trending
    test_trending_endpoint()

    print_separator("TEST COMPLETE")


if __name__ == "__main__":
    main()
