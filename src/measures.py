"""Centralized business measures for CivicPulse Phase 1."""

import pandas as pd


def request_volume(df):
    """Return the total number of service requests."""
    return len(df)


def median_time_to_close(df):
    """Return the median closure time in hours for valid completed requests."""
    valid = df[
        (df["status"] == "COMPLETED")
        & (~df["invalid_duration_flag"])
        & (df["closure_minutes"].notna())
    ]
    if valid.empty:
        return 0.0

    return float(valid["closure_minutes"].median() / 60)


def p90_time_to_close(df):
    """Return the 90th percentile closure time in hours for valid completed requests."""
    valid = df[
        (df["status"] == "COMPLETED")
        & (~df["invalid_duration_flag"])
        & (df["closure_minutes"].notna())
    ]
    if valid.empty:
        return 0.0

    return float(valid["closure_minutes"].quantile(0.90) / 60)


def open_backlog(df):
    """Return the number of requests not marked as completed."""
    return int((df["status"] != "COMPLETED").sum())


def share_closed_within_allowed_time(df, allowed_hours):
    """Return the percentage of valid completed requests closed within the allowed time."""
    if allowed_hours < 0:
        raise ValueError("allowed_hours cannot be negative")

    valid = df[
        (df["status"] == "COMPLETED")
        & (~df["invalid_duration_flag"])
        & (df["closure_minutes"].notna())
    ]

    if valid.empty:
        return 0.0

    within_time = (valid["closure_minutes"] <= allowed_hours * 60).sum()

    return float((within_time / len(valid)) * 100)