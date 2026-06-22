#!/usr/bin/env python3
"""
Trending Searches Module for the Search Typeahead System.

This module implements two ranking modes for search suggestions:

1. BASIC MODE: Sort suggestions purely by total all-time count (descending).
   Simple and fast, but doesn't reflect recent interest.

2. TRENDING MODE: Use time-windowed scoring that combines total count
   with recent search activity. This allows queries experiencing a
   sudden surge in searches to rank higher temporarily.

The key insight is that trending searches should be boosted based on
RECENT activity, not just historical popularity. This is achieved by:
- Maintaining a rolling window of recent search events (last 60 minutes)
- Computing a trending_score = total_count + (recent_count * RECENCY_BOOST)
- This temporary boost fades naturally as events expire from the window

This approach avoids permanent over-ranking because:
- recent_count only counts events in the last 60 minutes
- the deque auto-expires old events (rolling window)
- once the time window passes, the boost disappears naturally
"""

import threading
import time
from collections import Counter, deque
from typing import Dict, List, Optional, Tuple

import database

# Configuration Constants
RECENCY_BOOST = 500  # Multiplier for recent search counts
RECENT_WINDOW_MINUTES = 60  # Time window in minutes for recent searches
RECENT_WINDOW_SECONDS = RECENT_WINDOW_MINUTES * 60
MAX_SUGGESTIONS = 10  # Default number of suggestions to return
TOP_QUERIES_LIMIT = 50  # Number of top queries to fetch for trending computation


class TrendingEngine:
    """
    Engine for computing trending search scores.

    Maintains a time-windowed log of recent searches and combines this
    with total counts to compute trending scores that reflect both
    historical popularity and recent interest.

    Attributes:
        recent_searches: Deque of (query, timestamp) tuples.
        recent_counts: Counter for quick recent count lookups.
        lock: Thread lock for safe concurrent access.
    """

    def __init__(
        self,
        recency_boost: int = RECENCY_BOOST,
        window_minutes: int = RECENT_WINDOW_MINUTES
    ):
        """
        Initialize the trending engine.

        Args:
            recency_boost: Multiplier applied to recent search counts.
            window_minutes: Duration of the rolling window in minutes.
        """
        self.recency_boost = recency_boost
        self.window_minutes = window_minutes
        self.window_seconds = window_minutes * 60

        # Rolling window of recent searches
        # Each entry is (query, timestamp)
        self.recent_searches: deque = deque()

        # Counter for quick recent count lookups
        self.recent_counts: Counter = Counter()

        # Lock for thread-safe access
        self.lock = threading.Lock()

    def add_search(self, query: str) -> None:
        """
        Record a search event.

        Adds the search to the rolling window and updates the counter.
        Also cleans up expired events if needed.

        Args:
            query: The search query that was submitted.
        """
        current_time = time.time()

        with self.lock:
            # Add the new search event
            self.recent_searches.append((query, current_time))
            self.recent_counts[query] += 1

            # Clean up expired events periodically
            # Do this about every 100 additions to avoid overhead
            if len(self.recent_searches) % 100 == 0:
                self._cleanup_expired()

    def _cleanup_expired(self) -> None:
        """
        Remove expired events from the rolling window.

        Events older than the window are removed and the counter is updated.

        This is called periodically to prevent memory growth.
        """
        current_time = time.time()
        cutoff_time = current_time - self.window_seconds

        # Remove expired events from the left (oldest) side of deque
        while self.recent_searches and self.recent_searches[0][1] < cutoff_time:
            query, _ = self.recent_searches.popleft()
            self.recent_counts[query] -= 1
            if self.recent_counts[query] <= 0:
                del self.recent_counts[query]

    def get_recent_count(self, query: str) -> int:
        """
        Get the number of recent searches for a query.

        Args:
            query: The query to check.

        Returns:
            Number of times this query was searched in the recent window.
        """
        with self.lock:
            # Ensure counts are accurate before returning
            self._cleanup_expired()
            return self.recent_counts.get(query, 0)

    def compute_trending_score(self, query: str, total_count: int) -> int:
        """
        Compute the trending score for a query.

        Formula: trending_score = total_count + (recent_count * RECENCY_BOOST)

        This means:
        - A query with 1000 total searches and 10 recent searches
          gets: 1000 + (10 * 500) = 6000
        - A query with 500 total searches but 20 recent searches
          gets: 500 + (20 * 500) = 10500 (ranks higher!)

        Args:
            query: The query to score.
            total_count: The total all-time count from the database.

        Returns:
            The computed trending score.
        """
        recent_count = self.get_recent_count(query)
        return total_count + (recent_count * self.recency_boost)

    def rank_suggestions(
        self,
        suggestions: List[Tuple[str, int]],
        mode: str = "basic"
    ) -> List[Tuple[str, int]]:
        """
        Rank suggestions based on the specified mode.

        Args:
            suggestions: List of (query, count) tuples from database.
            mode: Ranking mode - "basic" or "trending".

        Returns:
            Sorted list of (query, score) tuples.
            For basic mode, score is the count.
            For trending mode, score is the trending_score.
        """
        if mode == "basic":
            # Basic mode: just return as-is (already sorted by count)
            return suggestions

        # Trending mode: compute trending scores
        ranked = []
        for query, count in suggestions:
            score = self.compute_trending_score(query, count)
            ranked.append((query, score))

        # Sort by score descending
        ranked.sort(key=lambda x: x[1], reverse=True)
        return ranked

    def get_trending_top10(self) -> List[Dict]:
        """
        Get the top 10 trending searches globally.

        Fetches the top queries by total count, then re-ranks them
        by trending score to identify currently trending items.

        Returns:
            List of dictionaries with query, count, recent_count, and score.
        """
        # Get top queries by total count
        top_queries = database.get_top_queries(limit=TOP_QUERIES_LIMIT)

        if not top_queries:
            return []

        # Compute trending scores
        trending_list = []
        for query, total_count in top_queries:
            recent_count = self.get_recent_count(query)
            score = self.compute_trending_score(query, total_count)
            trending_list.append({
                'query': query,
                'count': total_count,
                'recent_count': recent_count,
                'score': score
            })

        # Sort by trending score
        trending_list.sort(key=lambda x: x['score'], reverse=True)

        # Return top 10
        return trending_list[:MAX_SUGGESTIONS]

    def get_stats(self) -> Dict:
        """
        Get trending engine statistics.

        Returns:
            Dictionary with recent searches count and configuration.
        """
        with self.lock:
            return {
                'recent_searches_count': len(self.recent_searches),
                'unique_queries_in_window': len(self.recent_counts),
                'recency_boost': self.recency_boost,
                'window_minutes': self.window_minutes
            }

    def clear(self) -> None:
        """
        Clear all recent searches data.

        Used for testing.
        """
        with self.lock:
            self.recent_searches.clear()
            self.recent_counts.clear()


# Global trending engine instance
_trending_instance: Optional[TrendingEngine] = None
_trending_lock = threading.Lock()


def get_trending_engine() -> TrendingEngine:
    """
    Get the global trending engine instance (singleton pattern).

    Returns:
        The global TrendingEngine instance.
    """
    global _trending_instance
    if _trending_instance is None:
        with _trending_lock:
            if _trending_instance is None:
                _trending_instance = TrendingEngine()
    return _trending_instance


def reset_trending_engine() -> None:
    """
    Reset the global trending engine instance.

    Used for testing.
    """
    global _trending_instance
    with _trending_lock:
        _trending_instance = None