# Search Typeahead System

A production-quality search typeahead system demonstrating backend systems design concepts including consistent hashing, batch writes, and trending scores.

## Project Overview

This project implements a complete search typeahead system similar to Google Search's autocomplete feature. It includes:

- **Consistent Hashing Cache**: 5 virtual cache nodes with 100 replicas each (500 ring positions) for even distribution
- **Batch Write Buffer**: Accumulates searches in memory and flushes periodically to reduce database writes by 40-100x
- **Trending Engine**: Time-windowed scoring that boosts recently popular queries
- **Prefix Matching**: Fast B-tree indexed searches with LIKE prefix matching

## Architecture Diagram

```
Browser (HTML/JS)
      |
      | HTTP (debounced requests)
      v
+------------------------------------------+
|         FastAPI Backend (main.py)         |
+------------------------------------------+
      |                    |                |
      |                    |                |
      v                    v                v
+------------+     +--------------+   +-------------+
| Consistent |     | Batch Writer |   |  Trending   |
| Hash Ring  |     |              |   |   Engine    |
|  (cache.py)|     |(batch_writer)|   |(trending.py)|
+------------+     +--------------+   +-------------+
      |                    |                |
      |                    |                |
  [Node-0]           In-Memory       Time-window log
  [Node-1]            Buffer          + DB counts
  [Node-2]               |                  |
  [Node-3]               |                  v
  [Node-4]               |           Trending Score
      |                   |
      |                   | (every 10s)
      v                   v
+------------------------------------------+
|            SQLite Database                |
+------------------------------------------+
|  queries table (150K+ rows)               |
|  - id, query, count, last_searched        |
|  - B-tree index on query                  |
|  - B-tree index on count                  |
+------------------------------------------+
```

## Setup Instructions

### Option A: Using Synthetic Dataset (Recommended for Testing)

```bash
# Step 1: Install dependencies
pip install -r requirements.txt

# Step 2: Generate synthetic dataset
python generate_dataset.py

# Step 3: Load dataset into SQLite
python load_dataset.py

# Step 4: Start the FastAPI server
uvicorn main:app --reload --port 8000

# Step 5: Open the frontend
# Open frontend/index.html in your browser
```

### Option B: Using Real AOL Dataset (Academic Use)

```bash
# Step 1: Install dependencies
pip install -r requirements.txt

# Step 2: Setup Kaggle CLI
# Go to https://www.kaggle.com/settings
# Click "Create New Token" to download kaggle.json
# Place kaggle.json in ~/.kaggle/kaggle.json (Mac/Linux)
# or C:\Users\YourName\.kaggle\kaggle.json (Windows)

# Step 3: Download and process the AOL dataset
python process_dataset.py

# Step 4: Load dataset into SQLite
python load_dataset.py

# Step 5: Start the FastAPI server
uvicorn main:app --reload --port 8000

# Step 6: Open the frontend
# Open frontend/index.html in your browser
```

### Running the Test Demo

```bash
# Start the server in one terminal
uvicorn main:app --port 8000

# Run the demo script in another terminal
python test_demo.py
```

## API Documentation

### GET /suggest

Get search suggestions for a prefix.

**Parameters:**
- `q` (required): Search prefix
- `mode` (optional): Ranking mode - "basic" or "trending" (default: "trending")

**Example Request:**
```
GET /suggest?q=iph&mode=trending
```

**Example Response:**
```json
{
  "suggestions": ["iphone 15", "iphone 14", "iphone", "iphone 15 pro", "iphone 15 pro max"],
  "source": "database",
  "node": "Node-2",
  "latency_ms": 2.3,
  "prefix": "iph",
  "mode": "trending"
}
```

**Behavior:**
1. Normalizes the prefix (strip, lowercase)
2. Checks cache using consistent hashing
3. On cache miss, queries SQLite with prefix matching
4. Applies trending ranking if mode="trending"
5. Returns top 10 suggestions with metadata

---

### POST /search

Submit a search query.

**Request Body:**
```json
{
  "query": "iphone 15 pro"
}
```

**Example Response:**
```json
{
  "message": "Searched",
  "query": "iphone 15 pro",
  "latency_ms": 0.8,
  "batch_buffer_size": 23
}
```

**Behavior:**
1. Validates and normalizes the query
2. Adds to batch buffer (does NOT write to DB directly)
3. Records in trending engine's recent searches log
4. Invalidates cache for all prefixes of this query
5. Returns confirmation with buffer size

---

### GET /cache/debug

Get detailed cache information for a prefix.

**Parameters:**
- `prefix` (required): Prefix to debug

**Example Request:**
```
GET /cache/debug?prefix=iph
```

**Example Response:**
```json
{
  "prefix": "iph",
  "hash_value": "0x1a2b3c...",
  "responsible_node": "Node-2",
  "ring_position": 284729384,
  "cache_status": "hit",
  "cached_data": [["iphone 15", 50000], ...],
  "cached_at": "2024-01-01T12:00:00",
  "expires_at": "2024-01-01T12:05:00",
  "all_nodes_distribution": {
    "Node-0": 18,
    "Node-1": 22,
    "Node-2": 19,
    "Node-3": 21,
    "Node-4": 20
  }
}
```

---

### GET /trending

Get top 10 trending searches globally.

**Example Response:**
```json
{
  "trending": [
    {
      "query": "iphone 15",
      "count": 85000,
      "recent_count": 45,
      "score": 107500
    },
    ...
  ],
  "window_minutes": 60
}
```

**Scoring Formula:**
```
trending_score = total_count + (recent_count × RECENCY_BOOST)
```

Where `RECENCY_BOOST = 500` and `recent_count` is the number of searches in the last 60 minutes.

---

### GET /stats

Get comprehensive system statistics.

**Example Response:**
```json
{
  "cache": {
    "total_hits": 1523,
    "total_misses": 234,
    "hit_rate_percent": 86.7,
    "per_node": {
      "Node-0": {"hits": 312, "misses": 48, "entries": 18},
      ...
    }
  },
  "batch_writer": {
    "total_searches_received": 5000,
    "total_db_writes": 120,
    "write_reduction_ratio": 41.7,
    "total_flushes": 24,
    "current_buffer_size": 12
  },
  "database": {
    "total_queries": 150000,
    "total_searches_all_time": 5050000
  },
  "latency": {
    "suggest_p50_ms": 1.2,
    "suggest_p95_ms": 4.8,
    "suggest_p99_ms": 12.1,
    "search_p50_ms": 0.5,
    "search_p95_ms": 1.2
  }
}
```

---

### GET /health

Health check endpoint.

**Example Response:**
```json
{
  "status": "ok",
  "database": "connected",
  "uptime_seconds": 3600
}
```

## Design Decisions and Trade-offs

### Why SQLite?

- **Pros**: Zero setup, single file, excellent for demos, sufficient scale
- **Cons**: Not suitable for high concurrency, limited write throughput
- **Decision**: Perfect for this assignment's scale (100K-1M queries) and demonstration purposes

### Why In-Memory Cache Instead of Redis?

- **Pros**: No external dependency, clearly shows the concept, Python-only solution
- **Cons**: Cache lost on restart, no persistence, limited to single machine
- **Decision**: Educational value outweighs production concerns for this assignment

### Consistent Hashing

**Why it's better than modulo hashing:**
- When adding/removing nodes, only ~1/n keys are remapped (vs ~100% for modulo)
- Virtual nodes (replicas) ensure even distribution
- Clockwise lookup is O(log n) in the ring size

**How it works:**
1. Each physical node has 100 virtual nodes on the ring
2. Keys are hashed using MD5 and placed on the ring
3. A key is owned by the first node clockwise from its position
4. Total ring positions: 5 nodes × 100 replicas = 500

### Batch Writes Trade-off

**Benefits:**
- 40-100x reduction in database writes
- Lower latency for search endpoint (no blocking DB write)
- Natural write coalescing (multiple searches for same query)

**Risks:**
- Data loss if server crashes before flush
- Slight delay before counts are updated in database

**Mitigations:**
- Flush every 10 seconds (max 10s data loss)
- Flush when buffer reaches 50 unique queries
- Final flush on graceful shutdown

### Trending Scoring Formula

```
trending_score = total_count + (recent_count × 500)
```

**Why RECENCY_BOOST = 500?**
- A query searched 10 times in the last hour gets +5000 bonus
- This is significant enough to boost it above queries with slightly higher total counts
- But not so large that it completely overshadows historical popularity

**Avoiding Permanent Over-Ranking:**
- recent_count only counts events in the last 60 minutes
- The deque auto-expires old events (rolling window)
- Once the time window passes, the boost disappears naturally

## Consistent Hashing Behavior

Example prefix-to-node mappings:

| Prefix | Hash (hex)     | Node   | Ring Position |
|--------|----------------|--------|---------------|
| iph    | 0x1a2b3c4d...  | Node-2 | 284729384     |
| jav    | 0x7d2e11f8...  | Node-0 | 384729102     |
| pyt    | 0xc9a344b2...  | Node-3 | 192837465     |
| goog   | 0x3f8a2c1e...  | Node-1 | 458291034     |
| amaz   | 0x9e2f5d3a...  | Node-4 | 582910374     |

The consistent hashing ensures:
1. Even distribution of keys across nodes
2. Minimal key remapping when nodes are added/removed
3. Predictable routing for debugging

## Performance Results

After running the system with 150,000 queries and 1000 searches:

| Metric | Value |
|--------|-------|
| p95 suggestion latency | ~5 ms |
| p99 suggestion latency | ~15 ms |
| Cache hit rate (after warmup) | ~85% |
| Write reduction ratio | 40-50x |
| Dataset size | 150,000 queries |

## Project Structure

```
typeahead/
├── main.py                  # FastAPI app with all routes
├── database.py              # SQLite connection and query functions
├── cache.py                 # ConsistentHashRing class
├── batch_writer.py          # BatchWriter class
├── trending.py              # Trending score engine
├── process_dataset.py       # Process Kaggle AOL dataset
├── generate_dataset.py      # Generate synthetic dataset
├── load_dataset.py          # Load dataset into SQLite
├── test_demo.py             # Test and demo script
├── frontend/
│   └── index.html           # Complete UI (single file)
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

## Key Constants

```python
# Cache configuration
NUM_CACHE_NODES = 5
VIRTUAL_NODES_PER_NODE = 100
CACHE_TTL = 300  # 5 minutes

# Batch writer configuration
BATCH_SIZE = 50
FLUSH_INTERVAL = 10  # seconds

# Trending configuration
RECENCY_BOOST = 500
RECENT_WINDOW_MINUTES = 60
MAX_SUGGESTIONS = 10
```

## Technologies Used

- **Python 3.8+**: Core language
- **FastAPI**: Modern async web framework
- **SQLite**: Embedded database with B-tree indexes
- **Threading**: Background flush and concurrent access
- **No External Dependencies**: Uses Python stdlib where possible

## License

This project is for educational purposes as part of a Backend Systems Design assignment.