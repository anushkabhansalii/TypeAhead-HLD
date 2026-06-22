#!/usr/bin/env python3
"""
Process the Kaggle AOL Search Dataset.

This script downloads and processes the AOL user session collection dataset
from Kaggle, cleaning and aggregating search queries for the typeahead system.

Usage:
    python process_dataset.py

Prerequisites:
    - Install kaggle CLI: pip install kaggle
    - Set up Kaggle API credentials at ~/.kaggle/kaggle.json
    - See: https://www.kaggle.com/docs/api
"""

import os
import re
import zipfile
from pathlib import Path
from typing import List, Tuple

import pandas as pd

# Configuration
DATASET_NAME = "dineshydv/aol-user-session-collection-500k"
DOWNLOAD_DIR = Path(__file__).parent
OUTPUT_FILE = DOWNLOAD_DIR / "dataset.csv"
MIN_COUNT = 2  # Minimum frequency to include query
MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 100


def download_dataset() -> Path:
    """
    Download the AOL dataset from Kaggle.

    Returns:
        Path to the downloaded zip file.

    Raises:
        RuntimeError: If kaggle CLI is not available or download fails.
    """
    print("Downloading AOL dataset from Kaggle...")
    print(f"Dataset: {DATASET_NAME}")

    zip_path = DOWNLOAD_DIR / "aol-user-session-collection-500k.zip"

    if zip_path.exists():
        print(f"Dataset already downloaded: {zip_path}")
        return zip_path

    # Use Kaggle CLI to download
    exit_code = os.system(f"kaggle datasets download -d {DATASET_NAME} -p {DOWNLOAD_DIR}")

    if exit_code != 0:
        raise RuntimeError(
            "Failed to download dataset. Ensure kaggle CLI is installed "
            "and credentials are configured at ~/.kaggle/kaggle.json"
        )

    print(f"Downloaded: {zip_path}")
    return zip_path


def extract_dataset(zip_path: Path) -> List[Path]:
    """
    Extract the dataset zip file.

    Args:
        zip_path: Path to the downloaded zip file.

    Returns:
        List of paths to extracted data files.
    """
    print("Extracting dataset...")

    extract_dir = DOWNLOAD_DIR / "aol_data"
    extract_dir.mkdir(exist_ok=True)

    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(extract_dir)

    # Find all .txt files (the dataset contains tab-separated files)
    data_files = list(extract_dir.glob("**/*.txt"))

    print(f"Extracted {len(data_files)} data files")
    for f in data_files:
        print(f"  - {f.name}")

    return data_files


def clean_query(query: str) -> str:
    """
    Clean a single query string.

    Args:
        query: Raw query string.

    Returns:
        Cleaned query string or empty string if invalid.
    """
    if pd.isna(query) or not isinstance(query, str):
        return ""

    # Strip whitespace and convert to lowercase
    query = query.strip().lower()

    # Check length constraints
    if len(query) < MIN_QUERY_LENGTH or len(query) > MAX_QUERY_LENGTH:
        return ""

    # Remove queries that are only numbers
    if query.replace(" ", "").isdigit():
        return ""

    # Allow spaces, hyphens, apostrophes, and alphanumeric
    # Remove special characters
    pattern = r"[^a-z0-9\s\-']"
    query = re.sub(pattern, "", query)

    # Remove multiple spaces
    query = re.sub(r"\s+", " ", query).strip()

    return query


def process_data_files(data_files: List[Path]) -> pd.DataFrame:
    """
    Process all data files and aggregate query counts.

    Args:
        data_files: List of paths to data files.

    Returns:
        DataFrame with columns: query, count
    """
    all_queries: List[str] = []

    print("\nProcessing data files...")

    for file_path in data_files:
        print(f"  Reading: {file_path.name}")

        try:
            # Read tab-separated file
            # The AOL dataset has columns: AnonID, Query, QueryTime, ItemRank, ClickURL
            df = pd.read_csv(
                file_path,
                sep='\t',
                usecols=['Query'],
                on_bad_lines='skip',
                dtype={'Query': str},
                encoding='latin-1',
                engine='python'
            )

            # Drop null queries
            df = df.dropna(subset=['Query'])
            df['Query'] = df['Query'].astype(str)

            all_queries.extend(df['Query'].tolist())
            print(f"    Loaded {len(df):,} queries")

        except Exception as e:
            print(f"    Warning: Error reading {file_path.name}: {e}")
            continue

    print(f"\nTotal raw queries read: {len(all_queries):,}")

    # Clean all queries
    print("Cleaning queries...")
    cleaned_queries = [clean_query(q) for q in all_queries]

    # Remove empty queries
    cleaned_queries = [q for q in cleaned_queries if q]

    print(f"Total valid queries after cleaning: {len(cleaned_queries):,}")

    # Count frequency of each unique query
    print("Counting query frequencies...")
    query_counts = pd.Series(cleaned_queries).value_counts()

    print(f"Total unique queries: {len(query_counts):,}")

    # Filter by minimum count
    query_counts = query_counts[query_counts >= MIN_COUNT]
    print(f"Queries with count >= {MIN_COUNT}: {len(query_counts):,}")

    # Create DataFrame
    result_df = pd.DataFrame({
        'query': query_counts.index,
        'count': query_counts.values
    })

    # Sort by count descending
    result_df = result_df.sort_values('count', ascending=False).reset_index(drop=True)

    return result_df


def save_dataset(df: pd.DataFrame) -> None:
    """
    Save the processed dataset to CSV.

    Args:
        df: DataFrame with query and count columns.
    """
    print(f"\nSaving dataset to: {OUTPUT_FILE}")
    df.to_csv(OUTPUT_FILE, index=False, encoding='utf-8')

    # Get file size
    file_size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)
    print(f"File size: {file_size_mb:.2f} MB")


def print_stats(df: pd.DataFrame) -> None:
    """
    Print dataset statistics.

    Args:
        df: DataFrame with query and count columns.
    """
    print("\n" + "=" * 60)
    print("DATASET STATISTICS")
    print("=" * 60)

    print(f"\nTotal queries: {len(df):,}")
    print(f"Total searches (sum of counts): {df['count'].sum():,}")
    print(f"Average count: {df['count'].mean():.2f}")
    print(f"Median count: {df['count'].median():.0f}")
    print(f"Max count: {df['count'].max():,}")
    print(f"Min count: {df['count'].min():,}")

    print("\nTop 10 most frequent queries:")
    print("-" * 40)
    for i, row in df.head(10).iterrows():
        print(f"  {i + 1:2d}. {row['query']:<40} ({row['count']:,})")

    print("\n" + "=" * 60)


def main() -> None:
    """Main entry point for dataset processing."""
    print("=" * 60)
    print("AOL SEARCH DATASET PROCESSOR")
    print("=" * 60)

    try:
        # Step 1: Download dataset
        zip_path = download_dataset()

        # Step 2: Extract dataset
        data_files = extract_dataset(zip_path)

        if not data_files:
            print("Error: No data files found after extraction")
            return

        # Step 3: Process and aggregate
        df = process_data_files(data_files)

        # Step 4: Save to CSV
        save_dataset(df)

        # Step 5: Print statistics
        print_stats(df)

        print(f"\nDataset saved to {OUTPUT_FILE}")
        print("Next step: python load_dataset.py")

    except Exception as e:
        print(f"\nError: {e}")
        raise


if __name__ == "__main__":
    main()
