"""Pandera validation checks for CivicPulse Phase 1."""

import pandas as pd
import pandera as pa

REQUEST_SCHEMA = pa.DataFrameSchema(
    {
        "request_id": pa.Column(str, nullable=False),
        "site_id": pa.Column(str, nullable=False),
        "priority": pa.Column(str, nullable=False),
        "status": pa.Column(str, nullable=False),
    },
    coerce=True,
)


def validate_requests(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate request records against REQUEST_SCHEMA.

    Returns (clean_df, rejected_df), where rejected_df has a ``reason_code`` column.
    """
    rejected_columns = list(df.columns) + ["reason_code"]
    empty_rejected = pd.DataFrame(columns=rejected_columns)

    try:
        clean_df = REQUEST_SCHEMA.validate(df, lazy=True)
        return clean_df, empty_rejected
    except pa.errors.SchemaErrors as exc:
        failure_cases = exc.failure_cases
        bad_indices = (
            failure_cases["index"].dropna().unique().tolist()
            if "index" in failure_cases.columns
            else []
        )
        if not bad_indices:
            rejected_df = df.copy()
            rejected_df["reason_code"] = "SCHEMA_ERROR"
            return df.iloc[0:0].copy(), rejected_df

        bad_mask = df.index.isin(bad_indices)
        clean_subset = df.loc[~bad_mask].copy()
        clean_df = REQUEST_SCHEMA.validate(clean_subset) if not clean_subset.empty else clean_subset
        rejected_df = df.loc[bad_mask].copy()
        rejected_df["reason_code"] = "SCHEMA_VALIDATION_FAILED"
        return clean_df, rejected_df
