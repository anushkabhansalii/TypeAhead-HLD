#!/usr/bin/env python3
"""
Batch Writer Module for the Search Typeahead System.

This module implements a batch write buffer that accumulates search queries
in memory and flushes them to the database in batches. This dramatically
reduces the number of database writes compared to writing on every search.

Trade-offs:
- PRO: Much fewer database writes (40x-100x reduction typical)
- PRO: Lower latency for search endpoint (no blocking DB write)
- CON: Risk of data loss if server crashes before flush
- CON: Slight delay before counts are updated in database

Configuration:
- BATCH_SIZE: Number of unique queries before triggering a flush
- FLUSH_INTERVAL: Maximum time between flushes in seconds
"""

import logging
import threading
import time
from typing import Dict, List, Optional, Tuple

import database

# Configuration Constants
BATCH_SIZE = 50  # Flush when buffer reaches 50 unique queries
FLUSH_INTERVAL = 10  # Flush every 10 seconds regardless of buffer size

# Configure logging
logger = logging.getLogger(__name__)


class BatchWriter:
    """
    A batch write buffer for accumulating and flushing search queries.

    The buffer accumulates search counts in memory and periodically flushes
    them to the database in batches. This reduces database write load
    significantly.

    Attributes:
        buffer: Dictionary mapping queries to their count increments.
        buffer_lock: Thread lock for safe concurrent access.
        total_searches_received: Total number of searches processed.
        total_db_writes: Total number of individual DB write operations.
        total_flushes: Total number of batch flushes performed.
        _running: Flag indicating if the background flush thread is running.
        _flush_thread: Background thread for periodic flushing.
    """

    def __init__(self, batch_size: int = BATCH_SIZE, flush_interval: int = FLUSH_INTERVAL):
        """
        Initialize the batch writer.

        Args:
            batch_size: Maximum buffer size before triggering a flush.
            flush_interval: Maximum seconds between flushes.
        """
        self.batch_size = batch_size
        self.flush_interval = flush_interval

        # In-memory buffer: query -> count increment
        self.buffer: Dict[str, int] = {}

        # Thread lock for buffer access
        self.buffer_lock = threading.Lock()

        # Statistics
        self.total_searches_received = 0
        self.total_db_writes = 0
        self.total_flushes = 0

        # Background flush thread
        self._running = False
        self._flush_thread: Optional[threading.Thread] = None

    def add_search(self, query: str) -> int:
        """
        Add a search query to the batch buffer.

        Args:
            query: The search query to add.

        Returns:
            Current buffer size after adding the query.
        """
        with self.buffer_lock:
            # Increment or initialize the count for this query
            if query in self.buffer:
                self.buffer[query] += 1
            else:
                self.buffer[query] = 1

            self.total_searches_received += 1
            buffer_size = len(self.buffer)

        # Trigger flush if buffer is full
        if buffer_size >= self.batch_size:
            self.flush()

        return buffer_size

    def flush(self) -> Tuple[int, int]:
        """
        Flush the buffer to the database.

        Copies the buffer, clears it, then writes all entries to the database.
        Uses INSERT OR REPLACE to handle both updates and inserts.

        Returns:
            Tuple of (number of unique queries flushed, total count increments).
        """
        # Step 1: Acquire lock and copy buffer
        with self.buffer_lock:
            if not self.buffer:
                return (0, 0)

            buffer_copy = dict(self.buffer)
            self.buffer.clear()
            buffer_size = len(buffer_copy)

        # Step 2: Release lock and write to DB
        # (This allows new searches to continue during DB write)

        # Prepare data for database
        queries_to_write = list(buffer_copy.items())
        total_increments = sum(buffer_copy.values())

        # Write to database
        try:
            database.upsert_queries(queries_to_write)
            self.total_db_writes += buffer_size
            self.total_flushes += 1

            logger.info(
                f"Flushed {buffer_size} unique queries, "
                f"{total_increments} total search increments to DB"
            )

        except Exception as e:
            logger.error(f"Error flushing to database: {e}")
            # Put the entries back in the buffer on failure
            with self.buffer_lock:
                for query, count in buffer_copy.items():
                    if query in self.buffer:
                        self.buffer[query] += count
                    else:
                        self.buffer[query] = count
            raise

        return (buffer_size, total_increments)

    def start_background_flush(self) -> None:
        """
        Start the background flush thread.

        Creates and starts a daemon thread that periodically flushes the buffer.
        """
        if self._running:
            return

        self._running = True
        self._flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self._flush_thread.start()
        logger.info("Background flush thread started")

    def stop_background_flush(self) -> None:
        """
        Stop the background flush thread and perform final flush.

        Signals the thread to stop and performs one final flush.
        """
        self._running = False

        # Final flush before shutdown
        try:
            self.flush()
            logger.info("Final flush completed on shutdown")
        except Exception as e:
            logger.error(f"Error during final flush: {e}")

    def _flush_loop(self) -> None:
        """
        Internal loop for background flushing.

        Runs in a daemon thread and flushes every FLUSH_INTERVAL seconds.
        """
        while self._running:
            time.sleep(self.flush_interval)
            if self._running:
                try:
                    self.flush()
                except Exception as e:
                    logger.error(f"Error in background flush: {e}")

    def get_stats(self) -> Dict:
        """
        Get batch writer statistics.

        Returns:
            Dictionary with buffer and write statistics.
        """
        with self.buffer_lock:
            buffer_size = len(self.buffer)
            total_increments = sum(self.buffer.values())

        write_reduction = (
            self.total_searches_received / self.total_db_writes
            if self.total_db_writes > 0 else 0
        )

        return {
            'total_searches_received': self.total_searches_received,
            'total_db_writes': self.total_db_writes,
            'write_reduction_ratio': round(write_reduction, 2),
            'total_flushes': self.total_flushes,
            'current_buffer_size': buffer_size,
            'current_buffer_increments': total_increments
        }

    def get_current_buffer_size(self) -> int:
        """
        Get the current number of unique queries in the buffer.

        Returns:
            Number of unique queries waiting to be flushed.
        """
        with self.buffer_lock:
            return len(self.buffer)


# Global batch writer instance
_batch_writer_instance: Optional[BatchWriter] = None
_batch_writer_lock = threading.Lock()


def get_batch_writer() -> BatchWriter:
    """
    Get the global batch writer instance (singleton pattern).

    Returns:
        The global BatchWriter instance.
    """
    global _batch_writer_instance
    if _batch_writer_instance is None:
        with _batch_writer_lock:
            if _batch_writer_instance is None:
                _batch_writer_instance = BatchWriter()
    return _batch_writer_instance


def reset_batch_writer() -> None:
    """
    Reset the global batch writer instance.

    Used for testing.
    """
    global _batch_writer_instance
    with _batch_writer_lock:
        if _batch_writer_instance is not None:
            _batch_writer_instance.stop_background_flush()
        _batch_writer_instance = None
