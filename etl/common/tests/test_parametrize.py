"""
Tests for Parametrize Module
"""

import unittest
from datetime import datetime, timedelta
from pathlib import Path
import sys
import json
import tempfile
import shutil

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.parametrize import (
    parse_iso8601_duration,
    generate_date_range,
    parametrize
)


class TestISO8601DurationParser(unittest.TestCase):
    """Test ISO 8601 duration parsing"""

    def test_parse_one_day(self):
        """Test parsing 1 day duration"""
        result = parse_iso8601_duration('+P1DT00H00M00S')
        expected = timedelta(days=1)
        self.assertEqual(result, expected)

    def test_parse_multiple_days(self):
        """Test parsing multiple days"""
        result = parse_iso8601_duration('P7DT00H00M00S')
        expected = timedelta(days=7)
        self.assertEqual(result, expected)

    def test_parse_hours_minutes_seconds(self):
        """Test parsing hours, minutes, and seconds"""
        result = parse_iso8601_duration('P0DT12H30M45S')
        expected = timedelta(hours=12, minutes=30, seconds=45)
        self.assertEqual(result, expected)

    def test_invalid_format(self):
        """Test that invalid format raises ValueError"""
        with self.assertRaises(ValueError):
            parse_iso8601_duration('invalid')


class TestDateRangeGenerator(unittest.TestCase):
    """Test date range generation"""

    def test_generate_single_day(self):
        """Test generating single day range"""
        dates = generate_date_range('2024-10-16', '2024-10-16', timedelta(days=1))
        self.assertEqual(len(dates), 1)
        self.assertEqual(dates[0], datetime(2024, 10, 16))

    def test_generate_multiple_days(self):
        """Test generating multiple days"""
        dates = generate_date_range('2024-10-16', '2024-10-18', timedelta(days=1))
        self.assertEqual(len(dates), 3)
        self.assertEqual(dates[0], datetime(2024, 10, 16))
        self.assertEqual(dates[1], datetime(2024, 10, 17))
        self.assertEqual(dates[2], datetime(2024, 10, 18))

    def test_generate_weekly_increment(self):
        """Test generating dates with weekly increment"""
        dates = generate_date_range('2024-10-01', '2024-10-15', timedelta(days=7))
        self.assertEqual(len(dates), 3)


class TestParametrizeIntegration(unittest.TestCase):
    """Integration tests for parametrize function"""

    def setUp(self):
        """Set up test environment"""
        self.test_dir = tempfile.mkdtemp()
        self.original_dir = Path.cwd()

    def tearDown(self):
        """Clean up test environment"""
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_parametrize_creates_tasks_file(self):
        """Test that parametrize creates tasks.json file"""
        import os

        # Create test config
        config = {
            "date_config": {
                "begin_date": "2024-10-16",
                "end_date": "2024-10-18",
                "time_increment": "+P1DT00H00M00S"
            },
            "locations": [
                {
                    "name": "amsterdam",
                    "sensors": ["temperature_2m", "relative_humidity_2m"]
                }
            ],
            "local_storage": {
                "raw_output_dir": "data/raw/{location_name}/%Y%m%d.parquet",
                "structured_output_dir": "data/structured/{location_name}/%Y%m.parquet"
            }
        }

        config_path = Path(self.test_dir) / 'workload.json'
        with open(config_path, 'w') as f:
            json.dump(config, f)

        os.chdir(self.test_dir)

        try:
            parametrize()

            tasks_path = Path(self.test_dir) / 'tasks.json'
            self.assertTrue(tasks_path.exists())

            with open(tasks_path, 'r') as f:
                tasks_data = json.load(f)

            self.assertIn('tasks', tasks_data)
            self.assertIn('config', tasks_data)

            tasks = tasks_data['tasks']
            self.assertEqual(len(tasks), 3)

            for task in tasks:
                self.assertIn('location_name', task)
                self.assertIn('date', task)
                self.assertIn('sensors', task)

        finally:
            os.chdir(self.original_dir)


if __name__ == '__main__':
    unittest.main()