# Dataset

**LLM Latency Tracker: `daily_aggregates.csv`**
Provider: llmlatency.dev · License: **CC-BY-4.0** (redistribution allowed with attribution)
Kaggle: https://www.kaggle.com/datasets/llmlatency/llm-latency-tracker
DOI: 10.5281/zenodo.24241853 · Probe and aggregation code: https://github.com/mazamaka/llm-latency-tracker

Attribution: *Latency data © llmlatency.dev, licensed under CC-BY-4.0.*

## Files

| File | Description |
|---|---|
| `raw/daily_aggregates.csv` | Original Kaggle file, unchanged (27,236 rows, 2026-07-23 to 2026-12-07). |
| `processed/cleaned_latency_data.csv` | Final cleaned, filtered subset written by the pipeline. |

## Columns (raw file)

| Column | Meaning | Unit |
|---|---|---|
| `date` | Calendar day (UTC) of the daily aggregate | YYYY-MM-DD |
| `provider` | Model API provider (e.g., google, groq) | text |
| `region` | Probe location (`ap-tokyo`, `us-central`, `eu-hetzner`, `sa-east`, `sa-west`) | text |
| `probe_type` | `network` (connection/TTFB probe) or `inference` (real model request) | text |
| `metric` | `ttfb` (time to first byte) or `ttft` (time to first token) | text |
| `p50_ms` | Median latency of that day's probes | ms |
| `p95_ms` | 95th-percentile latency of that day's probes | ms |
| `samples` | Number of probes that day (72 scheduled for inference) | count |
| `success_pct` | Percentage of probes that succeeded | % |

## Re-downloading

If `raw/daily_aggregates.csv` is missing, download the dataset from the Kaggle link above, extract
`daily_aggregates.csv` from the ZIP, and place it in `data/raw/` without opening and re-saving it in Excel.
