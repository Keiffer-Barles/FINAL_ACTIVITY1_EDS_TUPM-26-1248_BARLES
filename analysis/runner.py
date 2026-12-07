"""
Runs all eight pipeline stages in order and exports the results (Stage 8).
Called by the dashboard's "Run Analysis" button and by main.py.
"""
import json
import time
from datetime import datetime, timezone

import pandas as pd

from . import config
from .pipeline import PipelineError, apply_filter, clean_data, load_dataset, standardize
from .statistics import analyze
from .visualize import make_animations, make_static_plots

RESULTS_FILE = config.OUTPUT_TABLES / "results.json"


def _jsonable(obj):
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if hasattr(obj, "item"):          # NumPy scalar
        return obj.item()
    if isinstance(obj, pd.Timestamp):
        return obj.strftime("%Y-%m-%d")
    return obj


def run_pipeline() -> dict:
    """Load -> Standardize -> Filter -> Clean -> Analyze -> Visualize -> Export.
    Raises PipelineError with a readable message for expected data problems."""
    timings = {}
    t0 = time.perf_counter()

    t = time.perf_counter(); raw, load_log = load_dataset(); timings["load"] = time.perf_counter() - t
    t = time.perf_counter(); std, std_log = standardize(raw); timings["standardize"] = time.perf_counter() - t
    t = time.perf_counter(); filt, filt_log = apply_filter(std); timings["filter"] = time.perf_counter() - t
    t = time.perf_counter(); clean, clean_log = clean_data(filt); timings["clean"] = time.perf_counter() - t
    t = time.perf_counter(); stats = analyze(clean); timings["analyze"] = time.perf_counter() - t
    t = time.perf_counter(); static = make_static_plots(clean); timings["static_graphs"] = time.perf_counter() - t
    t = time.perf_counter(); anims = make_animations(clean); timings["animations"] = time.perf_counter() - t

    # ---- Stage 8: export
    t = time.perf_counter()
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.OUTPUT_TABLES.mkdir(parents=True, exist_ok=True)
    clean.assign(date=clean["date"].dt.strftime("%Y-%m-%d")).to_csv(
        config.PROCESSED_DIR / "cleaned_latency_data.csv", index=False)

    summary_rows = [
        (f"Rows loaded from {load_log['file']} (day x provider x region x probe type)", load_log["rows_loaded"]),
        *[(f"Conversion failures: {k}", v) for k, v in std_log["conversion_failures"].items()],
        *[(f"After filter: {s['condition']}", s["rows"]) for s in filt_log["filter_steps"]],
        ("Rows with missing p50/p95 dropped", clean_log["missing_dropped"]),
        ("Duplicate rows removed", clean_log["duplicates_removed"]),
        ("Failed days removed (0 % probe success, latency stored as 0 ms)", clean_log["failed_days_removed"]),
        ("Invalid rows removed (p95 < p50, non-positive, success % outside 0-100)", clean_log["invalid_removed"]),
        (f"Low-coverage rows removed ({clean_log['min_samples_rule']})", clean_log["low_coverage_removed"]),
        ("Final rows analysed", clean_log["rows_out"]),
    ]
    pd.DataFrame(summary_rows, columns=["step", "rows"]).to_csv(
        config.OUTPUT_TABLES / "cleaning_summary.csv", index=False)

    desc_rows = [{"variable": var, "unit": config.VARIABLES[var][1], **{k: v for k, v in d.items()}}
                 for var, d in stats["descriptive"].items()]
    pd.DataFrame(desc_rows).round(4).to_csv(config.OUTPUT_TABLES / "descriptive_statistics.csv", index=False)

    grp_rows = []
    for code, g in stats["groups"].items():
        for var in ["p50", "p95", "tail_ratio"]:
            grp_rows.append({"group": g["label"], "variable": var, "n": g["n"],
                             **{k: g[var][k] for k in ["mean", "median", "std", "variance", "iqr", "skewness"]},
                             "spike_days": g["spike_days"], "spike_pct": g["spike_pct"]})
    pd.DataFrame(grp_rows).round(4).to_csv(config.OUTPUT_TABLES / "group_comparison.csv", index=False)
    pd.DataFrame(stats["providers"]).to_csv(config.OUTPUT_TABLES / "top_spike_providers.csv", index=False)
    timings["export"] = time.perf_counter() - t
    timings["total"] = time.perf_counter() - t0

    results = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "project": {"title": config.PROJECT_TITLE, "topic_id": config.TOPIC_ID,
                    "topic_name": config.TOPIC_NAME, "question": config.RESEARCH_QUESTION},
        "dataset": config.DATASET,
        "filter": config.UNIQUE_FILTER,
        "group_labels": config.GROUP_LABELS,
        "settings": {"ddof": config.DDOF, "spike_threshold": config.SPIKE_RATIO_THRESHOLD,
                     "iqr_multiplier": config.IQR_MULTIPLIER, "min_samples": config.MIN_SAMPLES},
        "logs": {"load": load_log, "standardize": std_log, "filter": filt_log, "clean": clean_log},
        "cleaning_summary": [{"step": s, "rows": r} for s, r in summary_rows],
        "subset": {"rows": len(clean), "providers": int(clean["provider"].nunique()),
                   "days": int(clean["date"].nunique()),
                   "first_day": clean["date"].min().strftime("%Y-%m-%d"),
                   "last_day": clean["date"].max().strftime("%Y-%m-%d")},
        "stats": stats,
        "files": {"static": static, "animations": anims},
        "timings_seconds": {k: round(v, 3) for k, v in timings.items()},
    }
    results = _jsonable(results)
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    return results


def load_results() -> dict | None:
    """Read the last saved results (cached run), or None if analysis was never run."""
    if not RESULTS_FILE.exists():
        return None
    try:
        with open(RESULTS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def load_preview(rows: int = 15) -> pd.DataFrame | None:
    path = config.PROCESSED_DIR / "cleaned_latency_data.csv"
    if not path.exists():
        return None
    return pd.read_csv(path, nrows=rows)


__all__ = ["run_pipeline", "load_results", "load_preview", "PipelineError"]
