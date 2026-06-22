#!/usr/bin/env python3
"""
Generate a realistic synthetic dataset for the Search Typeahead System.

This script generates 150,000 unique search queries with realistic patterns
and Zipf-distributed counts for testing the typeahead system.

Usage:
    python generate_dataset.py

Output:
    dataset.csv with columns: query, count
"""

import csv
import random
from pathlib import Path
from typing import List, Tuple

# Configuration
OUTPUT_FILE = Path(__file__).parent / "dataset.csv"
NUM_QUERIES = 150_000
MIN_COUNT = 50
MAX_COUNT = 1_000_000

# Query template data
TECH_TOPICS = [
    "tutorial", "documentation", "examples", "framework", "library",
    "course", "book", "vscode extension", "package", "module",
    "error", "exception", "debug", "performance", "optimization",
    "best practices", "tips", "tricks", "patterns", "architectures"
]

TECH_LANGUAGES = [
    "python", "javascript", "java", "typescript", "golang",
    "rust", "c++", "c#", "ruby", "php", "swift", "kotlin"
]

SOFTWARE_PRODUCTS = [
    "docker", "kubernetes", "aws", "azure", "git",
    "linux", "ubuntu", "windows", "macos", "mongodb",
    "postgres", "redis", "nginx", "apache", "tensorflow"
]

BRANDS = [
    "apple", "samsung", "google", "amazon", "microsoft",
    "sony", "lg", "dell", "hp", "lenovo", "asus", "acer",
    "nike", "adidas", "nvidia", "intel", "amd"
]

PRODUCTS = [
    "iphone", "galaxy", "pixel", "macbook", "ipad", "airpods",
    "tv", "laptop", "monitor", "headphones", "speaker", "watch",
    "airpods pro", "iphone 15", "iphone 14", "galaxy s24", "pixel 8"
]

PRODUCT_SUFFIXES = [
    "price", "review", "specs", "release date", "vs", "pro vs",
    "deals", "discount", "best", "worst", "problems", "issues"
]

SHOWS = [
    "stranger things", "breaking bad", "game of thrones", "the office",
    "friends", "squid game", "money heist", "dark", "peaky blinders",
    "mandalorian", "wandavision", "the last of us", "wednesday",
    "house of the dragon", "you", "bridgerton", "ozark", "better call saul"
]

MOVIES = [
    "avatar", "titanic", "avengers", "star wars", "jurassic park",
    "matrix", "interstellar", "inception", "dune", "oppenheimer",
    "barbie", "spiderman", "batman", "superman", "john wick"
]

ARTISTS = [
    "taylor swift", "drake", "ed sheeran", "beyonce", "rihanna",
    "bieber", "ariana grande", "dua lipa", "weeknd", "bad bunny",
    "eminem", "kanye west", "jay z", "kendrick", "travis scott"
]

CITIES = [
    "new york", "los angeles", "chicago", "houston", "phoenix",
    "philadelphia", "san antonio", "san diego", "dallas", "san jose",
    "austin", "jacksonville", "san francisco", "seattle", "denver",
    "boston", "miami", "atlanta", "las vegas", "portland"
]

VERBS = [
    "cook", "write", "draw", "paint", "play", "learn", "build",
    "fix", "install", "remove", "delete", "recover", "download",
    "convert", "make", "create", "reset", "cancel", "find"
]

NOUNS = [
    "password", "account", "file", "video", "photo", "image",
    "document", "pdf", "excel", "word", "powerpoint", "email",
    "website", "app", "phone", "computer", "laptop", "router"
]

CONCEPTS = [
    "blockchain", "cryptocurrency", "nft", "metaverse", "ai",
    "machine learning", "deep learning", "neural network", "cloud computing",
    "quantum computing", "cybersecurity", "devops", "microservices",
    "api", "rest", "graphql", "oauth", "jwt", "cors"
]

THINGS = [
    "sky blue", "fire hot", "water wet", "grass green", "snow cold",
    "coffee addictive", "sleep important", "exercise healthy"
]


def zipf_distribution(n: int, min_val: int, max_val: int) -> List[int]:
    """
    Generate Zipf-distributed values.

    Zipf's law: frequency ~ 1/rank, meaning few items have very high
    frequencies while most have low frequencies.

    Args:
        n: Number of values to generate.
        min_val: Minimum value.
        max_val: Maximum value.

    Returns:
        List of n integers following Zipf distribution.
    """
    values = []
    for i in range(1, n + 1):
        # Zipf: value inversely proportional to rank
        # Scale to our range
        rank = i
        zipf_val = 1.0 / (rank ** 0.7)  # Smooth exponent for realistic distribution
        values.append(zipf_val)

    # Normalize to our range
    max_zipf = max(values)
    min_zipf = min(values)

    result = []
    for v in values:
        normalized = (v - min_zipf) / (max_zipf - min_zipf)
        scaled = int(min_val + normalized * (max_val - min_val))
        result.append(max(min_val, scaled))

    return result


def generate_tech_queries() -> List[str]:
    """Generate technology-related queries."""
    queries = []

    # Language + topic
    for lang in TECH_LANGUAGES:
        for topic in TECH_TOPICS[:10]:
            queries.append(f"{lang} {topic}")
            queries.append(f"how to learn {lang}")
            queries.append(f"{lang} for beginners")

    # Software products
    for sw in SOFTWARE_PRODUCTS:
        queries.append(f"{sw} tutorial")
        queries.append(f"how to install {sw}")
        queries.append(f"{sw} vs")
        queries.append(f"{sw} alternatives")
        queries.append(f"{sw} documentation")

    return queries


def generate_product_queries() -> List[str]:
    """Generate product-related queries."""
    queries = []

    # Brand + product
    for brand in BRANDS:
        for product in PRODUCTS:
            queries.append(f"{brand} {product}")
            queries.append(f"{brand} {product} {random.choice(PRODUCT_SUFFIXES)}")

    # Standalone products with suffixes
    for product in PRODUCTS:
        for suffix in PRODUCT_SUFFIXES:
            queries.append(f"{product} {suffix}")

    # Best/worst products
    for product in PRODUCTS:
        queries.append(f"best {product} 2024")
        queries.append(f"{product} deals")

    return queries


def generate_entertainment_queries() -> List[str]:
    """Generate entertainment-related queries."""
    queries = []

    # Shows
    for show in SHOWS:
        queries.append(f"{show}")
        queries.append(f"{show} season {random.randint(1, 10)}")
        queries.append(f"{show} cast")
        queries.append(f"{show} ending")
        queries.append(f"{show} review")

    # Movies
    for movie in MOVIES:
        queries.append(f"{movie} trailer")
        queries.append(f"{movie} review")
        queries.append(f"{movie} box office")
        queries.append(f"{movie} sequel")

    # Artists
    for artist in ARTISTS:
        queries.append(f"{artist} songs")
        queries.append(f"{artist} tour")
        queries.append(f"{artist} new album")
        queries.append(f"{artist} concert")
        queries.append(f"{artist} lyrics")

    return queries


def generate_question_queries() -> List[str]:
    """Generate question-related queries."""
    queries = []

    # How to
    for verb in VERBS:
        for noun in NOUNS:
            queries.append(f"how to {verb} {noun}")
            queries.append(f"how do i {verb} {noun}")

    # What is
    for concept in CONCEPTS:
        queries.append(f"what is {concept}")
        queries.append(f"{concept} explained")
        queries.append(f"{concept} vs")
        queries.append(f"learn {concept}")

    # Why is
    for thing in THINGS:
        queries.append(f"why is {thing}")

    # Common questions
    queries.extend([
        "what time is it", "what day is today", "what is my ip",
        "what is the weather", "how are you", "how to make money",
        "how to lose weight", "how to tie a tie", "how to boil eggs"
    ])

    return queries


def generate_local_queries() -> List[str]:
    """Generate local search queries."""
    queries = []

    for city in CITIES:
        queries.append(f"{city} weather")
        queries.append(f"{city} restaurants")
        queries.append(f"{city} news")
        queries.append(f"{city} hotels")
        queries.append(f"{city} events")
        queries.append(f"{city} flights")
        queries.append(f"{city} things to do")
        queries.append(f"{city} airport")
        queries.append(f"restaurants near {city}")
        queries.append(f"hotels in {city}")

    return queries


def generate_miscellaneous_queries() -> List[str]:
    """Generate miscellaneous common search queries."""
    queries = []

    # High-frequency standalone queries
    common_queries = [
        "google", "facebook", "youtube", "gmail", "google maps",
        "translate", "calculator", "weather", "news", "maps",
        "amazon prime", "netflix", "spotify", "uber", "lyft",
        "doordash", "instacart", "grubhub", "postmates",
        "facebook login", "gmail login", "amazon login",
        "youtube music", "youtube to mp3", "youtube downloader",
        "google translate", "google docs", "google sheets",
        "microsoft word", "microsoft excel", "microsoft powerpoint",
        "zoom login", "teams login", "slack login",
        "linkedin", "twitter", "instagram", "tiktok", "pinterest",
        "reddit", "quora", "wikipedia", "imdb", "rotten tomatoes",
        "bank of america", "chase", "wells fargo", "paypal", "venmo",
        "irs", "turbotax", "h&r block", "tax filing",
        "covid", "covid vaccine", "covid symptoms", "flu symptoms",
        "starbucks near me", "mcdonalds near me", "walmart near me",
        "target near me", "costco near me", "whole foods near me",
        "gas station near me", "pharmacy near me", "hospital near me",
        "car wash near me", "oil change near me", "mechanic near me",
        "pizza near me", "chinese food near me", "mexican food near me",
        "sushi near me", "burger near me", "coffee near me"
    ]

    queries.extend(common_queries)

    # Shopping-related
    shopping = [
        "best buy", "amazon deals", "walmart black friday", "ebay",
        "etsy", "wish", "aliexpress", "wayfair", "ikea", "target deals"
    ]
    queries.extend(shopping)

    # Sports
    sports = [
        "nfl scores", "nba scores", "mlb scores", "nhl scores",
        "world cup", "olylympics", "super bowl", "march madness",
        "premier league", "champions league", "la liga", "serie a"
    ]
    queries.extend(sports)

    return queries


def add_typos_and_variations(queries: List[str]) -> List[str]:
    """Add common typos and variations of queries."""
    variations = []

    for query in queries[:1000]:  # Add variations for top 1000 queries
        # Common misspellings
        if "facebook" in query:
            variations.append(query.replace("facebook", "facebok"))
            variations.append(query.replace("facebook", "face book"))
        if "google" in query:
            variations.append(query.replace("google", "googl"))
            variations.append(query.replace("google", "googel"))
        if "youtube" in query:
            variations.append(query.replace("youtube", "youtub"))
            variations.append(query.replace("youtube", "you tube"))

        # With and without spaces
        words = query.split()
        if len(words) == 2:
            variations.append(words[0] + words[1])  # concatenated

    return variations


def main() -> None:
    """Main entry point for dataset generation."""
    print("=" * 60)
    print("SYNTHETIC DATASET GENERATOR")
    print("=" * 60)

    print("\nGenerating queries...")

    # Generate all query categories
    all_queries = []

    all_queries.extend(generate_tech_queries())
    print(f"  Tech queries: {len(all_queries):,}")

    all_queries.extend(generate_product_queries())
    print(f"  With product queries: {len(all_queries):,}")

    all_queries.extend(generate_entertainment_queries())
    print(f"  With entertainment queries: {len(all_queries):,}")

    all_queries.extend(generate_question_queries())
    print(f"  With question queries: {len(all_queries):,}")

    all_queries.extend(generate_local_queries())
    print(f"  With local queries: {len(all_queries):,}")

    all_queries.extend(generate_miscellaneous_queries())
    print(f"  With miscellaneous queries: {len(all_queries):,}")

    all_queries.extend(add_typos_and_variations(all_queries))
    print(f"  With variations: {len(all_queries):,}")

    # Remove duplicates and ensure we have enough queries
    unique_queries = list(set(all_queries))
    print(f"\nUnique queries generated: {len(unique_queries):,}")

    # If we don't have enough, generate more variations
    while len(unique_queries) < NUM_QUERIES:
        # Create more combinations
        extra_queries = []
        for q in unique_queries[:5000]:
            words = q.split()
            if len(words) >= 2:
                # Shuffle words
                random.shuffle(words)
                extra_queries.append(" ".join(words))
                # Add suffix
                extra_queries.append(f"{q} online")
                extra_queries.append(f"{q} free")
                extra_queries.append(f"best {q}")

        unique_queries = list(set(unique_queries + extra_queries))
        print(f"  Expanded to: {len(unique_queries):,}")

    # Take exactly NUM_QUERIES
    unique_queries = unique_queries[:NUM_QUERIES]
    print(f"Final query count: {len(unique_queries):,}")

    # Generate Zipf-distributed counts
    print("\nGenerating Zipf-distributed counts...")
    counts = zipf_distribution(len(unique_queries), MIN_COUNT, MAX_COUNT)

    # Combine queries with counts
    query_data = list(zip(unique_queries, counts))

    # Sort by count descending
    query_data.sort(key=lambda x: x[1], reverse=True)

    # Save to CSV
    print(f"\nSaving to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['query', 'count'])
        for query, count in query_data:
            writer.writerow([query, count])

    # Get file size
    file_size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)

    # Print statistics
    print("\n" + "=" * 60)
    print("DATASET STATISTICS")
    print("=" * 60)
    print(f"\nTotal queries: {len(query_data):,}")
    print(f"Total searches (sum of counts): {sum(counts):,}")
    print(f"Average count: {sum(counts) / len(counts):.0f}")
    print(f"Max count: {max(counts):,}")
    print(f"Min count: {min(counts):,}")

    print("\nTop 10 most frequent queries:")
    print("-" * 50)
    for i, (query, count) in enumerate(query_data[:10], 1):
        print(f"  {i:2d}. {query:<35} ({count:,})")

    print(f"\nFile size: {file_size_mb:.2f} MB")
    print(f"\nDataset saved to {OUTPUT_FILE}")
    print("\nNext step: python load_dataset.py")


if __name__ == "__main__":
    main()
