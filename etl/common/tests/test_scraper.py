"""
Tests for Scraper Module

Tests the API fetching, data conversion, and file saving functionality.
"""

import unittest
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import shutil
import pandas as pd
from unittest.mock import patch, Mock

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scraper.openmeteo import (
    convert_to_long_format,
    save_long_format_data,
    process_output_path
)


class TestDataConversion(unittest.TestCase):
    """Test data conversion from API response to LONG format"""

    def test_convert_to_long_format(self):
        """Test conversion from WIDE API format to LONG format"""
        # Mock API response
        api_data = {
            'hourly': {
                'time': ['2024-10-16T00:00', '2024-10-16T01:00', '2024-10-16T02:00'],
                'temperature_2m': [15.5, 14.8, 14.2],
                'relative_humidity_2m': [80, 82, 85]
            }
        }

        sensors = ['temperature_2m', 'relative_humidity_2m']
        location = 'amsterdam'

        df = convert_to_long_format(api_data, location, sensors)

        # Check structure
        self.assertEqual(list(df.columns), ['timestamp', 'location', 'sensor_name', 'value'])

        # Check data count: 3 timestamps * 2 sensors = 6 rows
        self.assertEqual(len(df), 6)

        # Check all locations are correct
        self.assertTrue((df['location'] == location).all())

        # Check sensor names
        unique_sensors = df['sensor_name'].unique()
        self.assertEqual(set(unique_sensors), set(sensors))

    def test_convert_empty_data(self):
        """Test conversion with empty API response"""
        api_data = {'hourly': {}}
        df = convert_to_long_format(api_data, 'amsterdam', ['temperature_2m'])

        self.assertTrue(df.empty)
        self.assertEqual(list(df.columns), ['timestamp', 'location', 'sensor_name', 'value'])

    def test_convert_missing_sensor(self):
        """Test conversion when a sensor has no data"""
        api_data = {
            'hourly': {
                'time': ['2024-10-16T00:00'],
                'temperature_2m': [15.5]
                # relative_humidity_2m is missing
            }
        }

        sensors = ['temperature_2m', 'relative_humidity_2m']
        df = convert_to_long_format(api_data, 'amsterdam', sensors)

        # Should only have data for temperature_2m
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['sensor_name'], 'temperature_2m')


class TestPathProcessing(unittest.TestCase):
    """Test output path template processing"""

    def test_process_path_with_location_and_date(self):
        """Test path processing with location and date placeholders"""
        template = "data/raw/{location_name}/%Y%m%d.parquet"
        location = "amsterdam"
        date = datetime(2024, 10, 16)

        result = process_output_path(template, location, date)
        expected = "data/raw/amsterdam/20241016.parquet"

        self.assertEqual(result, expected)

    def test_process_path_monthly(self):
        """Test path processing with monthly format"""
        template = "data/structured/{location_name}/%Y%m.parquet"
        location = "london"
        date = datetime(2024, 10, 16)

        result = process_output_path(template, location, date)
        expected = "data/structured/london/202410.parquet"

        self.assertEqual(result, expected)


class TestFileSaving(unittest.TestCase):
    """Test parquet file saving"""

    def setUp(self):
        """Set up common environment"""
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        """Clean up common environment"""
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_save_long_format_data(self):
        """Test saving DataFrame to parquet file"""
        # Create common DataFrame
        df = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'sensor_name': ['temperature_2m'],
            'value': [15.5]
        })

        output_path = Path(self.test_dir) / 'test_location' / 'common.parquet'
        save_long_format_data(df, str(output_path))

        # Verify file was created
        self.assertTrue(output_path.exists())

        # Verify data can be read back
        df_loaded = pd.read_parquet(output_path)
        self.assertEqual(len(df_loaded), 1)
        self.assertEqual(list(df_loaded.columns), ['timestamp', 'location', 'sensor_name', 'value'])


if __name__ == '__main__':
    unittest.main()