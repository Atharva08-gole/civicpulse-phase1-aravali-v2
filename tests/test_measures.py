"""Tests for the five centralized CivicPulse business measures."""

import unittest
import pandas as pd

from src.measures import (
    request_volume,
    median_time_to_close,
    p90_time_to_close,
    open_backlog,
    share_closed_within_allowed_time,
)


class TestBusinessMeasures(unittest.TestCase):

    def setUp(self):
        """Create a small dataset with manually known results."""
        self.df = pd.DataFrame({
            "request_id": ["R1", "R2", "R3", "R4", "R5"],
            "status": [
                "COMPLETED",
                "COMPLETED",
                "COMPLETED",
                "OPEN",
                "ASSIGNED",
            ],
            "closure_minutes": [60, 120, 180, None, None],
            "invalid_duration_flag": [
                False,
                False,
                False,
                False,
                False,
            ],
        })

    def test_request_volume(self):
        self.assertEqual(request_volume(self.df), 5)

    def test_median_time_to_close(self):
        self.assertEqual(median_time_to_close(self.df), 2.0)

    def test_p90_time_to_close(self):
        self.assertAlmostEqual(p90_time_to_close(self.df), 2.8)

    def test_open_backlog(self):
        self.assertEqual(open_backlog(self.df), 2)

    def test_share_closed_within_allowed_time(self):
        self.assertAlmostEqual(
            share_closed_within_allowed_time(self.df, 2),
            66.6666666667,
            places=5,
        )


if __name__ == "__main__":
    unittest.main()