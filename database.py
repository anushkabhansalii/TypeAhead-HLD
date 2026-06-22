#!/usr/bin/env python3
"""
Database module for the Search Typeahead System.

This module provides SQLite database operations including connection management,
query operations, and statistics retrieval.

All database operations use parameterized queries to prevent SQL injection.
"""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

# Configuration
DATABASE_FILE = Path(__file__).parent / "typeahead.db"

# Thread-local storage for database connections
_local = threading.local()


def get_connection() -> sqlite3.Connection:
    """
    Get a thread-local SQLite connection.

    Each thread gets its own connection to avoid threading issues.

    Returns:
        SQLite connection object with Row factory enabled.
    """
    if not hasattr(_local, 'connection'):
        _local.connection = sqlite3.connect(
            DATABASE_FILE,
            check_same_thread=False
        )
        _local.connection.row_factory = sqlite3.Row
    return _local.connection


@contextmanager
def get_db():
    """
    Context manager for database operations.

    Yields:
        SQLite connection object.
    """
    conn = get_connection()
    try:
        yield conn
    except Exception as e:
        conn.rollback()
        raise e


def get_suggestions(prefix: str, limit: int = 50) -> List[Tuple[str, int]]:
    """
    Retrieve suggestions for a given prefix.

    Args:
        prefix: The search prefix to match.
        limit: Maximum number of suggestions to return.

    Returns:
        List of (query, count) tuples, sorted by count descending.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT query, count FROM queries
            WHERE query LIKE ? || '%'
            ORDER BY count DESC
            LIMIT ?
            """,
            (prefix, limit)
        )
        results = cursor.fetchall()
        return [(row['query'], row['count']) for row in results]


def get_query_count(query: str) -> Optional[int]:
    """
    Get the count for a specific query.

    Args:
        query: The exact query string.

    Returns:
        The count if query exists, None otherwise.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT count FROM queries WHERE query = ?",
            (query,)
        )
        row = cursor.fetchone()
        return row['count'] if row else None


def upsert_queries(queries: List[Tuple[str, int]]) -> None:
    """
    Bulk insert or update multiple queries.

    Used by the batch writer to flush accumulated searches to the database.

    Args:
        queries: List of (query, count_increment) tuples.
    """
    if not queries:
        return

    with get_db() as conn:
        cursor = conn.cursor()

        for query, inc in queries:
            # Check if query exists
            cursor.execute(
                "SELECT count FROM queries WHERE query = ?",
                (query,)
            )
            row = cursor.fetchone()

            if row:
                # Update existing query
                cursor.execute(
                    """
                    UPDATE queries
                    SET count = count + ?,
                        last_searched = ?
                    WHERE query = ?
                    """,
                    (inc, datetime.utcnow().isoformat(), query)
                )
            else:
                # Insert new query
                cursor.execute(
                    """
                    INSERT INTO queries (query, count, last_searched)
                    VALUES (?, ?, ?)
                    """,
                    (query, inc, datetime.utcnow().isoformat())
                )

        conn.commit()


def get_top_queries(limit: int = 50) -> List[Tuple[str, int]]:
    """
    Get the top queries by total count.

    Used for computing trending scores.

    Args:
        limit: Maximum number of queries to return.

    Returns:
        List of (query, count) tuples, sorted by count descending.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT query, count FROM queries
            ORDER BY count DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = cursor.fetchall()
        return [(row['query'], row['count']) for row in rows]


def get_total_queries() -> int:
    """
    Get the total number of unique queries in the database.

    Returns:
        Count of unique queries.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM queries")
        return cursor.fetchone()[0]


def get_total_searches() -> int:
    """
    Get the sum of all query counts (total searches all time).

    Returns:
        Sum of all counts.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT SUM(count) FROM queries")
        result = cursor.fetchone()[0]
        return result if result else 0


def get_database_stats() -> dict:
    """
    Get comprehensive database statistics.

    Returns:
        Dictionary with database statistics.
    """
    return {
        "total_queries": get_total_queries(),
        "total_searches_all_time": get_total_searches()
    }


def init_database() -> bool:
    """
    Initialize database tables and indexes if they don't exist.

    Returns:
        True if initialization successful, False otherwise.
    """
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Create queries table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL UNIQUE,
                    count INTEGER NOT NULL DEFAULT 0,
                    last_searched TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_query ON queries(query)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_count ON queries(count DESC)
            """)

            conn.commit()
            return True

    except Exception as e:
        print(f"Error initializing database: {e}")
        return False


def health_check() -> bool:
    """
    Check if the database is accessible and healthy.

    Returns:
        True if database is healthy, False otherwise.
    """
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            return True
    except Exception:
        return False
