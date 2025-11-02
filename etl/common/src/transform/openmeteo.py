"""
Transform Module for Open-Meteo Data

This module transforms raw LONG format data to WIDE format and merges it
with existing historical data in the structured data lake.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set
import pandas as pd
from glob import glob

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_raw_data_for_location(location: str, date_range: List[str]) -> pd.DataFrame:
    """
    Load all raw LONG format parquet files for a location and date range.

    Args:
        location: Location name
        date_range: List of dates in YYYY-MM-DD format

    Returns:
        Combined DataFrame in LONG format
    """
    dfs = []

    for date_str in date_range:
        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
        # Match the raw output pattern: data/raw/{location}/%Y%m%d.parquet
        file_path = Path(f"data/raw/{location}/{date_obj.strftime('%Y%m%d')}.parquet")

        if file_path.exists():
            try:
                df = pd.read_parquet(file_path)
                dfs.append(df)
                logger.info(f"Loaded {len(df)} rows from {file_path}")
            except Exception as e:
                logger.error(f"Error loading {file_path}: {e}")
                continue
        else:
            logger.warning(f"File not found: {file_path}")

    if not dfs:
        logger.warning(f"No raw data files found for {location}")
        return pd.DataFrame(columns=['timestamp', 'location', 'sensor_name', 'value'])

    combined = pd.concat(dfs, ignore_index=True)
    logger.info(f"Combined {len(combined)} rows for {location}")

    return combined


def convert_long_to_wide(df_long: pd.DataFrame) -> pd.DataFrame:
    """
    Convert LONG format to WIDE format.

    LONG format: timestamp, location, sensor_name, value
    WIDE format: timestamp, location, sensor1, sensor2, sensor3, ...

    Args:
        df_long: DataFrame in LONG format

    Returns:
        DataFrame in WIDE format
    """
    if df_long.empty:
        logger.warning("Empty DataFrame provided for LONG to WIDE conversion")
        return pd.DataFrame()

    # Ensure timestamp is datetime with UTC timezone
    df_long['timestamp'] = pd.to_datetime(df_long['timestamp'], utc=True)

    # Pivot from LONG to WIDE format
    # Each unique (timestamp, location) combination becomes a row
    # Each sensor_name becomes a column
    df_wide = df_long.pivot_table(
        index=['timestamp', 'location'],
        columns='sensor_name',
        values='value',
        aggfunc='first'  # In case of duplicates, take first value
    ).reset_index()

    # Flatten column names (remove MultiIndex if present)
    df_wide.columns.name = None

    logger.info(f"Converted to WIDE format: {len(df_wide)} rows with {len(df_wide.columns)} columns")

    return df_wide


def load_historical_data(location: str, year_month: str) -> pd.DataFrame:
    """
    Load existing historical data for a location and month.

    Args:
        location: Location name
        year_month: Year-month in YYYYMM format

    Returns:
        DataFrame in WIDE format, or empty DataFrame if file doesn't exist
    """
    file_path = Path(f"data/structured/{location}/{year_month}.parquet")

    if file_path.exists():
        try:
            df = pd.read_parquet(file_path)
            # Ensure timestamp is datetime with UTC timezone
            df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
            logger.info(f"Loaded {len(df)} rows of historical data from {file_path}")
            return df
        except Exception as e:
            logger.error(f"Error loading historical data from {file_path}: {e}")
            return pd.DataFrame()
    else:
        logger.info(f"No historical data found at {file_path}")
        return pd.DataFrame()


def merge_with_historical(df_new: pd.DataFrame, df_historical: pd.DataFrame) -> pd.DataFrame:
    """
    Merge new data with historical data, avoiding duplicates.

    Args:
        df_new: New data in WIDE format
        df_historical: Historical data in WIDE format

    Returns:
        Merged DataFrame with no duplicate (timestamp, location) pairs
    """
    if df_historical.empty:
        logger.info("No historical data to merge - using only new data")
        return df_new

    if df_new.empty:
        logger.info("No new data to merge - using only historical data")
        return df_historical

    # Combine all columns from both DataFrames
    all_columns = set(df_new.columns) | set(df_historical.columns)

    # Ensure both DataFrames have all columns
    for col in all_columns:
        if col not in df_new.columns:
            df_new[col] = None
        if col not in df_historical.columns:
            df_historical[col] = None

    # Concatenate
    df_combined = pd.concat([df_historical, df_new], ignore_index=True)

    # Remove duplicates based on (timestamp, location)
    # Keep the last occurrence (new data takes precedence over historical)
    df_merged = df_combined.drop_duplicates(
        subset=['timestamp', 'location'],
        keep='last'
    ).sort_values('timestamp').reset_index(drop=True)

    logger.info(f"Merged data: {len(df_merged)} rows (historical: {len(df_historical)}, new: {len(df_new)})")

    return df_merged


def save_structured_data(df: pd.DataFrame, output_path: str):
    """
    Save DataFrame in WIDE format to a parquet file.

    Args:
        df: DataFrame in WIDE format
        output_path: Path to save the parquet file
    """
    output_file = Path(output_path)

    # Create directory if it doesn't exist
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Ensure timestamp is in the correct format
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)

    # Save to parquet
    df.to_parquet(output_file, index=False, engine='pyarrow')
    logger.info(f"Saved {len(df)} rows to {output_file}")


def process_output_path(path_template: str, location_name: str, date: datetime) -> str:
    """
    Process output path template by replacing placeholders.

    Args:
        path_template: Path template with placeholders like {location_name} and %Y%m
        location_name: Location name to replace {location_name}
        date: Date object to format date placeholders

    Returns:
        Processed path string
    """
    # Replace location placeholder
    path = path_template.replace('{location_name}', location_name)

    # Replace date format placeholders using strftime
    path = date.strftime(path)

    return path


def get_unique_months(dates: List[str]) -> Set[str]:
    """
    Extract unique year-months from a list of dates.

    Args:
        dates: List of dates in YYYY-MM-DD format

    Returns:
        Set of year-months in YYYYMM format
    """
    months = set()
    for date_str in dates:
        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
        months.add(date_obj.strftime('%Y%m'))
    return months


def transform():
    """
    Main transform function that:
    1. Loads tasks from tasks.json
    2. For each location and month:
        - Loads all raw LONG format data
        - Converts to WIDE format
        - Loads existing historical data
        - Merges new and historical data
        - Saves to structured_output_dir

    Handles errors gracefully - logs errors but continues processing.
    """
    logger.info("Starting transform stage")

    try:
        # Load tasks
        tasks_path = Path('tasks.json')
        logger.info(f"Loading tasks from {tasks_path}")

        with open(tasks_path, 'r') as f:
            tasks_data = json.load(f)

        tasks = tasks_data['tasks']
        config = tasks_data['config']
        logger.info(f"Loaded {len(tasks)} tasks")

        # Group tasks by location
        tasks_by_location = {}
        for task in tasks:
            location = task['location_name']
            if location not in tasks_by_location:
                tasks_by_location[location] = []
            tasks_by_location[location].append(task)

        logger.info(f"Processing {len(tasks_by_location)} locations")

        successful = 0
        failed = 0

        # Process each location
        for location, location_tasks in tasks_by_location.items():
            logger.info(f"Processing location: {location}")

            try:
                # Get all dates for this location
                dates = [task['date'] for task in location_tasks]

                # Get unique months to process
                months = get_unique_months(dates)
                logger.info(f"Processing {len(months)} month(s) for {location}: {sorted(months)}")

                for year_month in months:
                    logger.info(f"Processing {location} - {year_month}")

                    try:
                        # Load raw LONG format data
                        df_long = load_raw_data_for_location(location, dates)

                        if df_long.empty:
                            logger.warning(f"No raw data found for {location} - {year_month}")
                            failed += 1
                            continue

                        # Convert LONG to WIDE format
                        df_new_wide = convert_long_to_wide(df_long)

                        if df_new_wide.empty:
                            logger.warning(f"Conversion to WIDE format resulted in empty DataFrame for {location}")
                            failed += 1
                            continue

                        # Load historical data
                        df_historical = load_historical_data(location, year_month)

                        # Merge with historical data
                        df_merged = merge_with_historical(df_new_wide, df_historical)

                        # Process output path
                        # Use first date of the month for path formatting
                        first_date = datetime.strptime(f"{year_month}01", '%Y%m%d')
                        structured_output_dir = location_tasks[0]['structured_output_dir']
                        output_path = process_output_path(structured_output_dir, location, first_date)

                        # Save merged data
                        save_structured_data(df_merged, output_path)

                        successful += 1

                    except Exception as e:
                        logger.error(f"Error processing {location} - {year_month}: {e}", exc_info=True)
                        failed += 1
                        continue

            except Exception as e:
                logger.error(f"Error processing location {location}: {e}", exc_info=True)
                failed += 1
                continue

        logger.info(f"Transform stage completed: {successful} successful, {failed} failed")

        if failed > 0:
            logger.warning(f"{failed} operations failed - check logs for details")

    except FileNotFoundError as e:
        logger.error(f"Tasks file not found: {e}")
        logger.error("Run 'parametrize' and 'scrape' stages first")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in tasks file: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in transform stage: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    transform()