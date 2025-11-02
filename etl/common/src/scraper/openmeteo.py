"""
Scraper Module for Open-Meteo API
"""

import json
import logging
from datetime import datetime
from pathlib import Path
import requests
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

LOCATION_COORDS = {
    'amsterdam': {'latitude': 52.37, 'longitude': 4.89},
    'london': {'latitude': 51.51, 'longitude': -0.13}
}


def fetch_weather_data(location: str, date: str, sensors: list):
    """Fetch weather data from Open-Meteo Archive API."""
    if location not in LOCATION_COORDS:
        raise KeyError(f"Unknown location: {location}")

    coords = LOCATION_COORDS[location]
    url = "https://archive-api.open-meteo.com/v1/archive"

    params = {
        'latitude': coords['latitude'],
        'longitude': coords['longitude'],
        'start_date': date,
        'end_date': date,
        'hourly': ','.join(sensors),
        'timezone': 'UTC'
    }

    logger.info(f"Fetching data for {location} on {date}")

    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        logger.info(f"Successfully fetched data for {location} on {date}")
        return data
    except requests.RequestException as e:
        logger.error(f"Failed to fetch data for {location} on {date}: {e}")
        raise


def convert_to_long_format(data: dict, location: str, sensors: list):
    """Convert API response to LONG format."""
    hourly_data = data.get('hourly', {})
    timestamps = hourly_data.get('time', [])

    if not timestamps:
        logger.warning(f"No timestamps found in data for {location}")
        return pd.DataFrame(columns=['timestamp', 'location', 'sensor_name', 'value'])

    timestamps_dt = pd.to_datetime(timestamps)
    rows = []

    for sensor in sensors:
        sensor_values = hourly_data.get(sensor, [])

        if not sensor_values:
            logger.warning(f"No data found for sensor {sensor} at {location}")
            continue

        for timestamp, value in zip(timestamps_dt, sensor_values):
            rows.append({
                'timestamp': timestamp,
                'location': location,
                'sensor_name': sensor,
                'value': value
            })

    df = pd.DataFrame(rows)

    if not df.empty:
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)

    logger.info(f"Converted to LONG format: {len(df)} rows for {location}")
    return df


def save_long_format_data(df: pd.DataFrame, output_path: str):
    """Save DataFrame to parquet file."""
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_file, index=False, engine='pyarrow')
    logger.info(f"Saved {len(df)} rows to {output_file}")


def process_output_path(path_template: str, location_name: str, date: datetime):
    """Process output path template."""
    path = path_template.replace('{location_name}', location_name)
    path = date.strftime(path)
    return path


def scrape():
    """Main scrape function."""
    logger.info("Starting scrape stage")

    try:
        tasks_path = Path('output/tasks.json')
        logger.info(f"Loading tasks from {tasks_path}")

        with open(tasks_path, 'r') as f:
            tasks_data = json.load(f)

        tasks = tasks_data['tasks']
        logger.info(f"Loaded {len(tasks)} tasks")

        successful = 0
        failed = 0

        for i, task in enumerate(tasks, 1):
            location_name = task['location_name']
            date_str = task['date']
            sensors = task['sensors']
            raw_output_dir = task['raw_output_dir']

            logger.info(f"Processing task {i}/{len(tasks)}: {location_name} - {date_str}")

            try:
                data = fetch_weather_data(location_name, date_str, sensors)
                df = convert_to_long_format(data, location_name, sensors)

                if df.empty:
                    logger.warning(f"No data returned for {location_name} on {date_str}")
                    failed += 1
                    continue

                date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                output_path = process_output_path(raw_output_dir, location_name, date_obj)
                save_long_format_data(df, output_path)

                successful += 1

            except Exception as e:
                logger.error(f"Error processing {location_name} on {date_str}: {e}")
                failed += 1
                continue

        logger.info(f"Scrape completed: {successful} successful, {failed} failed")

    except Exception as e:
        logger.error(f"Error in scrape stage: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    scrape()