#!/usr/bin/env python3
"""
Consistent Hashing Cache Module for the Search Typeahead System.

This module implements a consistent hashing ring with virtual nodes for
distributing cache entries across multiple cache nodes. This approach
ensures even distribution and minimal key redistribution when nodes are
added or removed.

Key concepts:
- Consistent hashing: Keys are distributed on a virtual ring
- Virtual nodes: Each physical node has multiple positions on the ring
- MD5 hashing: Used for placing nodes and keys on the ring
- Clockwise lookup: Keys are owned by the first node clockwise from their position
"""

import hashlib
import threading
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

# Configuration Constants
NUM_CACHE_NODES = 5
VIRTUAL_NODES_PER_NODE = 100
CACHE_TTL = 300  # 5 minutes in seconds


class ConsistentHashRing:
    """
    A consistent hashing ring for distributing cache entries across nodes.

    This implementation uses:
    - 5 physical cache nodes (Node-0 through Node-4)
    - 100 virtual nodes per physical node (500 total ring positions)
    - MD5 hashing for key positioning
    - Clockwise lookup for key ownership

    Attributes:
        nodes: Dictionary mapping node names to cache dictionaries.
        ring: Sorted list of (position, node_name) tuples.
        node_hits: Dictionary tracking hits per node.
        node_misses: Dictionary tracking misses per node.
        total_hits: Total cache hits across all nodes.
        total_misses: Total cache misses across all nodes.
    """

    def __init__(self, num_nodes: int = NUM_CACHE_NODES, replicas: int = VIRTUAL_NODES_PER_NODE):
        """
        Initialize the consistent hash ring.

        Args:
            num_nodes: Number of physical cache nodes to create.
            replicas: Number of virtual nodes per physical node.
        """
        self.num_nodes = num_nodes
        self.replicas = replicas

        # Initialize cache nodes (each is a separate dictionary)
        self.nodes: Dict[str, Dict] = {
            f"Node-{i}": {} for i in range(num_nodes)
        }

        # Build the hash ring
        self.ring: List[Tuple[int, str]] = []
        self._build_ring()

        # Statistics tracking
        self.total_hits = 0
        self.total_misses = 0
        self.node_hits: Dict[str, int] = defaultdict(int)
        self.node_misses: Dict[str, int] = defaultdict(int)

        # Lock for thread-safe statistics updates
        self._stats_lock = threading.Lock()

    def _hash(self, key: str) -> int:
        """
        Compute the MD5 hash of a key and return as integer.

        Args:
            key: The string to hash.

        Returns:
            Integer representation of the MD5 hash.
        """
        return int(hashlib.md5(key.encode()).hexdigest(), 16)

    def _build_ring(self) -> None:
        """
        Build the hash ring with virtual nodes.

        For each physical node, creates 'replicas' virtual nodes at
        different positions on the ring based on hash values.
        """
        for i in range(self.num_nodes):
            node_name = f"Node-{i}"
            for j in range(self.replicas):
                # Create a unique key for each virtual node
                virtual_node_key = f"{node_name}:{j}"
                position = self._hash(virtual_node_key)
                self.ring.append((position, node_name))

        # Sort the ring by position
        self.ring.sort(key=lambda x: x[0])

    def get_node(self, key: str) -> str:
        """
        Find which node owns a given key on the consistent hash ring.

        Uses clockwise lookup: the key is owned by the first node whose
        position is >= the key's hash position.

        Args:
            key: The cache key to look up.

        Returns:
            Name of the node responsible for this key.
        """
        if not self.ring:
            return "Node-0"

        key_hash = self._hash(key)

        # Binary search for the first node >= key_hash
        for position, node_name in self.ring:
            if position >= key_hash:
                return node_name

        # Wrap around to the first node if key_hash is greater than all positions
        return self.ring[0][1]

    def cache_get(self, prefix: str) -> Optional[List[Tuple[str, int]]]:
        """
        Retrieve cached suggestions for a prefix.

        Checks if the prefix is cached and not expired, then returns the data.
        Updates statistics for hits and misses.

        Args:
            prefix: The search prefix to look up.

        Returns:
            List of (query, count) tuples if cached and valid, None otherwise.
        """
        node_name = self.get_node(prefix)
        node_cache = self.nodes[node_name]

        with self._stats_lock:
            if prefix in node_cache:
                entry = node_cache[prefix]
                current_time = time.time()

                # Check if cache entry has expired
                if current_time - entry['cached_at'] > entry['ttl']:
                    # Cache expired
                    del node_cache[prefix]
                    self.total_misses += 1
                    self.node_misses[node_name] += 1
                    return None

                # Cache hit
                self.total_hits += 1
                self.node_hits[node_name] += 1
                return entry['data']

            # Cache miss
            self.total_misses += 1
            self.node_misses[node_name] += 1
            return None

    def cache_set(self, prefix: str, data: List[Tuple[str, int]], ttl: int = CACHE_TTL) -> None:
        """
        Store suggestions for a prefix in the cache.

        Args:
            prefix: The search prefix to cache.
            data: List of (query, count) tuples to store.
            ttl: Time-to-live in seconds (default 300 = 5 minutes).
        """
        node_name = self.get_node(prefix)
        node_cache = self.nodes[node_name]

        node_cache[prefix] = {
            'data': data,
            'cached_at': time.time(),
            'ttl': ttl
        }

    def cache_invalidate(self, prefix: str) -> bool:
        """
        Remove a specific prefix from the cache.

        Args:
            prefix: The prefix to remove.

        Returns:
            True if the prefix was cached, False otherwise.
        """
        node_name = self.get_node(prefix)
        node_cache = self.nodes[node_name]

        if prefix in node_cache:
            del node_cache[prefix]
            return True
        return False

    def cache_invalidate_all_prefixes_of(self, query: str) -> int:
        """
        Invalidate cache entries for all prefixes of a query.

        When a query is searched, we need to invalidate cache for all its
        prefixes because their frequency ranking may have changed.

        Example: "iphone" invalidates: "i", "ip", "iph", "ipho", "iphon", "iphone"

        Args:
            query: The query that was searched.

        Returns:
            Number of cache entries invalidated.
        """
        invalidated = 0
        for i in range(1, len(query) + 1):
            prefix = query[:i]
            if self.cache_invalidate(prefix):
                invalidated += 1
        return invalidated

    def get_stats(self) -> Dict:
        """
        Get cache statistics.

        Returns:
            Dictionary with hit/miss counts and rates.
        """
        with self._stats_lock:
            total_requests = self.total_hits + self.total_misses
            hit_rate = (self.total_hits / total_requests * 100) if total_requests > 0 else 0

            per_node = {}
            for i in range(self.num_nodes):
                node_name = f"Node-{i}"
                per_node[node_name] = {
                    'hits': self.node_hits[node_name],
                    'misses': self.node_misses[node_name],
                    'entries': len(self.nodes[node_name])
                }

            return {
                'total_hits': self.total_hits,
                'total_misses': self.total_misses,
                'hit_rate_percent': round(hit_rate, 2),
                'per_node': per_node
            }

    def get_debug_info(self, prefix: str) -> Dict:
        """
        Get detailed debug information for a prefix.

        Args:
            prefix: The prefix to debug.

        Returns:
            Dictionary with debug information.
        """
        node_name = self.get_node(prefix)
        key_hash = self._hash(prefix)

        # Find the ring position of the responsible node
        ring_position = None
        for pos, name in self.ring:
            if name == node_name and pos >= key_hash:
                ring_position = pos
                break

        if ring_position is None:
            # Find the first node for this prefix
            for pos, name in self.ring:
                if name == node_name:
                    ring_position = pos
                    break

        # Check cache status
        node_cache = self.nodes[node_name]
        cache_entry = node_cache.get(prefix)

        if cache_entry:
            cache_status = "hit"
            cached_data = cache_entry['data']
            cached_at = cache_entry['cached_at']
            expires_at = cached_at + cache_entry['ttl']
            cached_at_str = time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(cached_at))
            expires_at_str = time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(expires_at))
        else:
            cache_status = "miss"
            cached_data = None
            cached_at_str = None
            expires_at_str = None

        # Calculate distribution across nodes
        distribution = {}
        for i in range(self.num_nodes):
            name = f"Node-{i}"
            distribution[name] = len(self.nodes[name])

        return {
            'prefix': prefix,
            'hash_value': hex(key_hash),
            'responsible_node': node_name,
            'ring_position': ring_position,
            'cache_status': cache_status,
            'cached_data': cached_data,
            'cached_at': cached_at_str,
            'expires_at': expires_at_str,
            'all_nodes_distribution': distribution
        }

    def clear_all(self) -> None:
        """
        Clear all cache entries across all nodes.
        """
        for node_name in self.nodes:
            self.nodes[node_name].clear()


# Global cache instance
_cache_instance: Optional[ConsistentHashRing] = None
_cache_lock = threading.Lock()


def get_cache() -> ConsistentHashRing:
    """
    Get the global cache instance (singleton pattern).

    Returns:
        The global ConsistentHashRing instance.
    """
    global _cache_instance
    if _cache_instance is None:
        with _cache_lock:
            if _cache_instance is None:
                _cache_instance = ConsistentHashRing()
    return _cache_instance


def reset_cache() -> None:
    """
    Reset the global cache instance.

    Used for testing.
    """
    global _cache_instance
    with _cache_lock:
        _cache_instance = None
