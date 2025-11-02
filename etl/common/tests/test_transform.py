"""
Tests for Transform Module
"""

import unittest
from datetime import datetime
from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transform.openmeteo import (
    convert_long_to_wide,
    merge_with_historical,
    process_output_path,
    get_unique_months
)


class TestLongToWideConversion(unittest.TestCase):
    """Test LONG to WIDE format conversion"""

    def test_convert_long_to_wide(self):
        """Test basic LONG to WIDE conversion"""
        df_long = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00', '2024-10-16 00:00:00',
                                         '2024-10-16 01:00:00', '2024-10-16 01:00:00'], utc=True),
            'location': ['amsterdam', 'amsterdam', 'amsterdam', 'amsterdam'],
            'sensor_name': ['temperature_2m', 'wind_speed_10m',
                            'temperature_2m', 'wind_speed_10m'],
            'value': [15.5, 10.2, 14.8, 11.0]
        })

        df_wide = convert_long_to_wide(df_long)

        self.assertIn('timestamp', df_wide.columns)
        self.assertIn('location', df_wide.columns)
        self.assertIn('temperature_2m', df_wide.columns)
        self.assertIn('wind_speed_10m', df_wide.columns)

        self.assertEqual(len(df_wide), 2)

        row1 = df_wide[df_wide['timestamp'] == pd.to_datetime('2024-10-16 00:00:00', utc=True)].iloc[0]
        self.assertEqual(row1['temperature_2m'], 15.5)
        self.assertEqual(row1['wind_speed_10m'], 10.2)

    def test_convert_empty_dataframe(self):
        """Test conversion with empty DataFrame"""
        df_long = pd.DataFrame(columns=['timestamp', 'location', 'sensor_name', 'value'])
        df_wide = convert_long_to_wide(df_long)

        self.assertTrue(df_wide.empty)

    def test_convert_multiple_locations(self):
        """Test conversion with multiple locations"""
        df_long = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'] * 4, utc=True),
            'location': ['amsterdam', 'amsterdam', 'london', 'london'],
            'sensor_name': ['temperature_2m', 'wind_speed_10m'] * 2,
            'value': [15.5, 10.2, 12.0, 8.5]
        })

        df_wide = convert_long_to_wide(df_long)

        self.assertEqual(len(df_wide), 2)
        locations = set(df_wide['location'].unique())
        self.assertEqual(locations, {'amsterdam', 'london'})


class TestDataMerging(unittest.TestCase):
    """Test merging new data with historical data"""

    def test_merge_with_no_historical(self):
        """Test merge when there's no historical data"""
        df_new = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'temperature_2m': [15.5]
        })
        df_historical = pd.DataFrame()

        df_merged = merge_with_historical(df_new, df_historical)

        self.assertEqual(len(df_merged), 1)
        pd.testing.assert_frame_equal(df_merged, df_new)

    def test_merge_with_no_new_data(self):
        """Test merge when there's no new data"""
        df_historical = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-01 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'temperature_2m': [12.0]
        })
        df_new = pd.DataFrame()

        df_merged = merge_with_historical(df_new, df_historical)

        self.assertEqual(len(df_merged), 1)
        pd.testing.assert_frame_equal(df_merged, df_historical)

    def test_merge_no_duplicates(self):
        """Test merge with no overlapping timestamps"""
        df_historical = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-01 00:00:00', '2024-10-02 00:00:00'], utc=True),
            'location': ['amsterdam', 'amsterdam'],
            'temperature_2m': [12.0, 13.0]
        })
        df_new = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00', '2024-10-17 00:00:00'], utc=True),
            'location': ['amsterdam', 'amsterdam'],
            'temperature_2m': [15.5, 14.8]
        })

        df_merged = merge_with_historical(df_new, df_historical)

        self.assertEqual(len(df_merged), 4)
        self.assertEqual(len(df_merged.drop_duplicates(subset=['timestamp', 'location'])), 4)

    def test_merge_with_duplicates(self):
        """Test merge with overlapping timestamps (new data should override)"""
        df_historical = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'temperature_2m': [10.0]
        })
        df_new = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'temperature_2m': [15.5]
        })

        df_merged = merge_with_historical(df_new, df_historical)

        self.assertEqual(len(df_merged), 1)
        self.assertEqual(df_merged.iloc[0]['temperature_2m'], 15.5)


class TestUtilityFunctions(unittest.TestCase):
    """Test utility functions"""

    def test_get_unique_months(self):
        """Test extracting unique months from date list"""
        dates = ['2024-10-16', '2024-10-17', '2024-10-31', '2024-11-01']
        months = get_unique_months(dates)

        self.assertEqual(months, {'202410', '202411'})

    def test_get_unique_months_single_month(self):
        """Test with dates in single month"""
        dates = ['2024-10-16', '2024-10-17', '2024-10-18']
        months = get_unique_months(dates)

        self.assertEqual(months, {'202410'})

    def test_process_output_path(self):
        """Test output path processing"""
        template = "data/structured/{location_name}/%Y%m.parquet"
        location = "amsterdam"
        date = datetime(2024, 10, 16)

        result = process_output_path(template, location, date)
        expected = "data/structured/amsterdam/202410.parquet"

        self.assertEqual(result, expected)


class TestDataQuality(unittest.TestCase):
    """Test data quality requirements"""

    def test_no_duplicate_timestamps(self):
        """Test that merged data has no duplicate (timestamp, location) pairs"""
        df_historical = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-01 00:00:00', '2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam', 'amsterdam'],
            'temperature_2m': [12.0, 10.0]
        })
        df_new = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00', '2024-10-17 00:00:00'], utc=True),
            'location': ['amsterdam', 'amsterdam'],
            'temperature_2m': [15.5, 14.8]
        })

        df_merged = merge_with_historical(df_new, df_historical)

        duplicates = df_merged.duplicated(subset=['timestamp', 'location'])
        self.assertFalse(duplicates.any())

    def test_timestamp_timezone(self):
        """Test that timestamps have UTC timezone"""
        df_long = pd.DataFrame({
            'timestamp': pd.to_datetime(['2024-10-16 00:00:00'], utc=True),
            'location': ['amsterdam'],
            'sensor_name': ['temperature_2m'],
            'value': [15.5]
        })

        df_wide = convert_long_to_wide(df_long)

        self.assertIsNotNone(df_wide['timestamp'].dt.tz)
        self.assertEqual(str(df_wide['timestamp'].dt.tz), 'UTC')


if __name__ == '__main__':
    unittest.main()