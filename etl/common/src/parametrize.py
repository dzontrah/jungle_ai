"""
Parametrize Module
"""

import json
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_iso8601_duration(duration_str: str) -> timedelta:
    """Parse ISO 8601 duration format to Python timedelta."""
    duration_str = duration_str.lstrip('+')
    pattern = r'P(?:(\d+)D)?T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?'
    match = re.match(pattern, duration_str)

    if not match:
        raise ValueError(f"Invalid ISO 8601 duration format: {duration_str}")

    days = int(match.group(1) or 0)
    hours = int(match.group(2) or 0)
    minutes = int(match.group(3) or 0)
    seconds = int(match.group(4) or 0)

    return timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


def generate_date_range(begin_date: str, end_date: str, increment: timedelta):
    """Generate list of dates between begin_date and end_date."""
    start = datetime.strptime(begin_date, '%Y-%m-%d')
    end = datetime.strptime(end_date, '%Y-%m-%d')

    dates = []
    current = start

    while current <= end:
        dates.append(current)
        current += increment

    return dates


def parametrize():
    """Main parametrize function."""
    logger.info("Starting parametrize stage")

    try:
        config_path = Path('config/workload.json')
        logger.info(f"Loading configuration from {config_path}")

        with open(config_path, 'r') as f:
            config = json.load(f)

        date_config = config['date_config']
        begin_date = date_config['begin_date']
        end_date = date_config['end_date']
        time_increment_str = date_config['time_increment']

        logger.info(f"Date range: {begin_date} to {end_date}")
        logger.info(f"Time increment: {time_increment_str}")

        time_increment = parse_iso8601_duration(time_increment_str)
        logger.info(f"Parsed increment: {time_increment}")

        dates = generate_date_range(begin_date, end_date, time_increment)
        logger.info(f"Generated {len(dates)} dates")

        tasks = []

        for location in config['locations']:
            location_name = location['name']
            sensors = location['sensors']

            for date in dates:
                task = {
                    'location_name': location_name,
                    'date': date.strftime('%Y-%m-%d'),
                    'sensors': sensors,
                    'raw_output_dir': config['local_storage']['raw_output_dir'],
                    'structured_output_dir': config['local_storage']['structured_output_dir']
                }
                tasks.append(task)

        logger.info(f"Generated {len(tasks)} tasks for {len(config['locations'])} locations")

        tasks_output = {
            'tasks': tasks,
            'config': config
        }

        # Ensure output directory exists
        output_dir = Path('output')
        output_dir.mkdir(exist_ok=True)

        tasks_path = Path('output/tasks.json')
        with open(tasks_path, 'w') as f:
            json.dump(tasks_output, f, indent=2)

        logger.info(f"Tasks saved to {tasks_path}")
        logger.info("Parametrize stage completed successfully")

        return tasks

    except Exception as e:
        logger.error(f"Error in parametrize stage: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    parametrize()