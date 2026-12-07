"""
Stages 1-4 of the data pipeline: Load, Standardize, Filter, Clean.

Each function receives a DataFrame, returns a new DataFrame (the original
data is never modified) and records what it did in a `log` dictionary so the
dashboard can show a traceable cleaning summary.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config


class PipelineError(Exception):
    """An expected data problem with a readable message for the dashboard."""


# ------------------------------------------------------------------ Stage 1
def load_dataset(raw_file: Path = config.RAW_FILE) -> tuple[pd.DataFrame, dict]:
    """Read the approved Kaggle CSV and verify that the required columns exist.
    Everything is read as text first so that Stage 2 can count conversion failures."""
    raw_file = Path(raw_file)
    if not raw_file.is_file():
        raise PipelineError(f"Dataset file not found: {raw_file.name}. Place the Kaggle file "
                            "daily_aggregates.csv in data/raw/ (see data/README.md).")
    try:
        df = pd.read_csv(raw_file, dtype=str, keep_default_na=False, na_values=[""])
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise PipelineError(f"The dataset file could not be read as CSV ({type(exc).__name__}).")
    except pd.errors.EmptyDataError:
        raise PipelineError("The dataset file is empty.")

    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in config.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise PipelineError(f"Required column(s) missing from the dataset: {', '.join(missing)}")
    if df.empty:
        raise PipelineError("The dataset file has a header but no rows.")

    return df, {"file": raw_file.name, "rows_loaded": len(df), "columns": list(df.columns)}


# ------------------------------------------------------------------ Stage 2
def standardize(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Convert dates and numbers, normalise text labels and count conversion failures."""
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], format="%Y-%m-%d", errors="coerce")
    failures = {"date": int(out["date"].isna().sum())}

    for col in config.NUMERIC_COLUMNS:
        if col in out.columns:
            converted = pd.to_numeric(out[col], errors="coerce")
            failures[col] = int((converted.isna() & out[col].notna()).sum())
            out[col] = converted.astype(float)

    for col in ["region", "provider", "probe_type", "metric"]:
        out[col] = out[col].astype(str).str.strip().str.lower()
    # Units: the source reports all latencies in milliseconds, so no unit conversion is needed.
    return out, {"conversion_failures": failures, "unit": "milliseconds (as reported by source)"}


# ------------------------------------------------------------------ Stage 3
def apply_filter(df: pd.DataFrame, rules: dict = config.UNIQUE_FILTER) -> tuple[pd.DataFrame, dict]:
    """Apply the approved unique filter and record the rows kept after each condition."""
    steps = [{"condition": "All standardized rows", "rows": len(df)}]

    out = df[(df["probe_type"] == rules["probe_type"]) & (df["metric"] == rules["metric"])]
    steps.append({"condition": f"probe_type = {rules['probe_type']} and metric = {rules['metric']}",
                  "rows": len(out)})

    out = out[out["region"].isin(rules["regions"])]
    steps.append({"condition": f"Region in {', '.join(rules['regions'])}", "rows": len(out)})

    start, end = pd.Timestamp(rules["start_date"]), pd.Timestamp(rules["end_date"])
    out = out[(out["date"] >= start) & (out["date"] <= end)]
    steps.append({"condition": f"Date between {rules['start_date']} and {rules['end_date']}",
                  "rows": len(out)})

    if out.empty:
        raise PipelineError("The unique filter removed every row. Check the regions and date "
                            "range in analysis/config.py.")
    return out.copy(), {"filter_steps": steps}


# ------------------------------------------------------------------ Stage 4
def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Handle missing values, remove genuine duplicates, exclude invalid or
    under-sampled rows, and derive the spike ratio (p95 / p50)."""
    out = df.copy()
    log = {"rows_in": len(out)}

    # Missing values: a row without p50 or p95 cannot be analysed, so it is dropped (not filled).
    missing_mask = out[["date", "p50_ms", "p95_ms"]].isna().any(axis=1)
    log["missing_dropped"] = int(missing_mask.sum())
    out = out[~missing_mask]

    # Duplicates: the same provider measured twice on the same day in the same region.
    dup_mask = out.duplicated(subset=["date", "region", "provider"], keep="first")
    log["duplicates_removed"] = int(dup_mask.sum())
    out = out[~dup_mask]

    # Failed days: every probe failed (0 % success) so the source stores 0 ms latency.
    failed_mask = (out["success_pct"] == 0) | (out["p50_ms"] <= 0)
    log["failed_days_removed"] = int(failed_mask.sum())
    out = out[~failed_mask]

    # Invalid values: physically impossible readings are excluded and counted.
    invalid_mask = ((out["p95_ms"] <= 0) | (out["p95_ms"] < out["p50_ms"]) |
                    (out["success_pct"] < 0) | (out["success_pct"] > 100) | (out["samples"] < 0))
    log["invalid_removed"] = int(invalid_mask.sum())
    out = out[~invalid_mask]

    # Coverage: too few probes make the daily percentiles unreliable.
    low_mask = out["samples"] < config.MIN_SAMPLES
    log["low_coverage_removed"] = int(low_mask.sum())
    log["min_samples_rule"] = f"samples >= {config.MIN_SAMPLES} of 72 scheduled inference probes per day"
    out = out[~low_mask].copy()

    # Derived variable: how many times larger the tail is than the median.
    out["tail_ratio"] = out["p95_ms"].to_numpy() / out["p50_ms"].to_numpy()
    out["spike_day"] = out["tail_ratio"] >= config.SPIKE_RATIO_THRESHOLD
    out["group"] = out[config.GROUP_COLUMN].map(config.GROUP_LABELS)

    log["rows_out"] = len(out)
    if len(out) < config.MIN_OBSERVATIONS:
        raise PipelineError(f"Only {len(out)} valid rows remain after cleaning; at least "
                            f"{config.MIN_OBSERVATIONS} are needed for a meaningful analysis.")
    return out.sort_values(["date", "region", "provider"]).reset_index(drop=True), log


def flag_outliers(values: np.ndarray, k: float = config.IQR_MULTIPLIER) -> dict:
    """Tukey IQR rule. Outliers are flagged and counted, not deleted."""
    values = np.asarray(values, dtype=float)
    q1, q3 = np.percentile(values, [25, 75])
    iqr = q3 - q1
    low, high = q1 - k * iqr, q3 + k * iqr
    mask = (values < low) | (values > high)
    return {"q1": float(q1), "q3": float(q3), "iqr": float(iqr),
            "lower_fence": float(low), "upper_fence": float(high),
            "flagged": int(mask.sum()), "flagged_pct": float(100 * mask.mean()),
            "mask": mask}
