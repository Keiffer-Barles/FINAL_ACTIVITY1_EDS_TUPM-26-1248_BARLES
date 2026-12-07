"""
Research configuration for AIP-01: Inference Latency Spikes.

Everything the pipeline needs to know about the dataset, the unique filter
and the comparison groups lives here, so the analysis is reproducible and
the dashboard can display exactly which settings produced the results.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- project
PROJECT_TITLE = "Regional Tail-Latency Spikes in LLM Inference Time-to-First-Token"
TOPIC_ID = "AIP-01"
TOPIC_NAME = "Inference Latency Spikes"
RESEARCH_QUESTION = (
    "How do median (p50) and tail (p95) time-to-first-token (TTFT) latency, and "
    "the size of latency spikes (p95 relative to p50), differ for hosted LLM "
    "inference APIs probed from Asia (Tokyo) and from the United States (Central)?"
)

# ---------------------------------------------------------------- dataset
DATASET = {
    "name": "LLM Latency Tracker - daily_aggregates.csv",
    "provider": "llmlatency.dev",
    "url": "https://www.kaggle.com/datasets/llmlatency/llm-latency-tracker",
    "file": "daily_aggregates.csv (Kaggle download, 27,236 rows, 2026-07-23 to 2026-12-07)",
    "code": "https://github.com/mazamaka/llm-latency-tracker (probe and aggregation code)",
    "doi": "10.5281/zenodo.24241853",
    "license": "CC-BY-4.0 (attribution: llmlatency.dev)",
    "method": ("Probes run from servers in several regions. Inference probes send a real "
               "streaming completion request to each provider's model API about every 20 "
               "minutes (72 scheduled per day) and record time-to-first-token (TTFT). Each "
               "row of daily_aggregates.csv gives the daily p50 and p95 of those probes, the "
               "number of probes (samples) and the percentage that succeeded."),
    "latency_definition": ("Time-to-first-token (TTFT): the time from sending the request until the "
                           "first generated token arrives at the probe. It INCLUDES network travel, "
                           "TLS, provider-side queuing and the model's prompt-processing (prefill) "
                           "step. It does NOT include the time to generate the rest of the answer."),
}

RAW_FILE = BASE_DIR / "data" / "raw" / "daily_aggregates.csv"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUT_STATIC = BASE_DIR / "outputs" / "static"
OUTPUT_ANIMATIONS = BASE_DIR / "outputs" / "animations"
OUTPUT_TABLES = BASE_DIR / "outputs" / "tables"

# Columns that must exist in the CSV (Stage 1)
REQUIRED_COLUMNS = ["date", "provider", "region", "probe_type", "metric",
                    "p50_ms", "p95_ms", "samples", "success_pct"]
NUMERIC_COLUMNS = ["p50_ms", "p95_ms", "samples", "success_pct"]

VARIABLES = {
    "p50_ms": ("Median TTFT (p50)", "ms"),
    "p95_ms": ("Tail TTFT (p95)", "ms"),
    "tail_ratio": ("Spike ratio (p95 / p50)", "unitless"),
    "success_pct": ("Daily probe success rate", "%"),
}

# ---------------------------------------------------------------- unique filter
# Change these values ONLY after your instructor approves the new filter.
UNIQUE_FILTER = {
    "probe_type": "inference",                 # Stage 3a: model inference probes only
    "metric": "ttft",                          # Stage 3a: time-to-first-token
    "regions": ["ap-tokyo", "us-central"],     # Stage 3b: comparison regions
    "start_date": "2026-07-24",                # Stage 3c: first day kept (inclusive)
    "end_date": "2026-12-07",                  # Stage 3c: last day kept (inclusive)
}

GROUP_COLUMN = "region"
GROUP_LABELS = {"ap-tokyo": "Asia (Tokyo)", "us-central": "US (Central)"}

# ---------------------------------------------------------------- cleaning rules
# Stage 4: a provider-day needs enough probes to give a trustworthy p50/p95.
# Inference probes are scheduled 72 times a day; 36 = at least half the day covered.
MIN_SAMPLES = 36

# ---------------------------------------------------------------- analysis settings
DDOF = 1                     # sample variance / standard deviation (the days are a sample)
SPIKE_RATIO_THRESHOLD = 2.0  # project-defined: a "spike day" has p95 >= 2 x p50
IQR_MULTIPLIER = 1.5         # Tukey fences for outlier flagging
MIN_OBSERVATIONS = 30        # minimum rows needed after filtering and cleaning
