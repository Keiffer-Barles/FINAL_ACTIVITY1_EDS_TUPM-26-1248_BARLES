# Regional Tail-Latency Spikes in LLM Inference Time-to-First-Token

**Topic ID:** AIP-01 (Inference Latency Spikes) · Pillar 8: AI Model Performance Metrics
**Course:** Computer Programming 1 Final Project, TUP Manila BSECE-1B (Engr. Dominic Keiffer R. Barles)

A Flask web application that continues **Laboratory Activity 10**. Users sign up, sign in, open a
protected research dashboard, run a Python data pipeline, view statistics, three static graphs and
two playable data animations, and sign out.

> Rename this folder and repository to `EDS_[StudentNumber]_[Surname]` before submitting.

---

## Research question

How do median (p50) and tail (p95) time-to-first-token (TTFT) latency, and the size of latency
spikes (p95 relative to p50), differ for hosted LLM inference APIs probed from Asia (Tokyo) and from
the United States (Central)?

## Dataset

| Item | Value |
|---|---|
| Name | LLM Latency Tracker, `daily_aggregates.csv` |
| Provider | llmlatency.dev |
| URL | https://www.kaggle.com/datasets/llmlatency/llm-latency-tracker |
| License | CC-BY-4.0 (attribution: llmlatency.dev) |
| Size | 27,236 rows, 2026-07-23 to 2026-12-07 |
| Variables used | `p50_ms`, `p95_ms` (ms), `samples` (count), `success_pct` (%), plus derived `tail_ratio` = p95/p50 |

**Latency definition:** TTFT is the time from sending a streaming request until the first generated token
arrives. It includes network travel, TLS, provider queuing and prompt processing. It does not include
generating the rest of the answer. See `data/README.md` for all columns.

### Unique filter (Stage 3, `analysis/config.py`)

1. `probe_type = inference` and `metric = ttft` (real model requests only)
2. `region` in `ap-tokyo`, `us-central` (the two comparison groups)
3. `date` from 2026-07-24 to 2026-12-07

### Cleaning (Stage 4)

Rows with missing p50/p95 are dropped. Duplicates are removed. Failed days (0 % success, stored as 0 ms)
and invalid values are excluded. Days with fewer than 36 of 72 scheduled probes are excluded. IQR
outliers are flagged but kept.

Row trace: 27,236 loaded → 1,753 inference/TTFT → 864 Tokyo + US → 8 failed days and 34 low-coverage
days removed → **822 provider-days analysed** (6 providers, 135 days).

---

## What was kept from Activity 10 and what is new

| Kept from Activity 10 | New in the final project |
|---|---|
| `app.py` with instance-relative config, Flask-SQLAlchemy (SQLite), Flask-Login | Secret key loaded from `.env`, not from source code |
| `models.py` `User` model with unique email and hashed password | CSRF protection on every POST, including Sign Out (POST only) |
| `forms.py` `RegisterForm` / `LoginForm` with Flask-WTF validators | Password confirmation, duplicate-account check, readable error messages |
| `base.html` shared layout, navigation and flash messages | Animated Sign Up, Sign In and Sign Out pages (CSS network-packet theme) |
| Protected `@login_required` page pattern (student list) | Protected research dashboard, dataset view and output downloads |
| `static/` CSS | `analysis/` pipeline package, Run Analysis button, Matplotlib graphs, Plotly animations |

## Project structure

```
app.py                  Flask entry point: config, routes, authentication, protected output routes
models.py               User account model (SQLite)
forms.py                Register, Login, Logout and Run Analysis forms
main.py                 Optional command-line pipeline runner
analysis/
  config.py             Dataset, unique filter, groups and analysis settings
  pipeline.py           Stages 1-4: load, standardize, filter, clean; IQR outlier flags
  statistics.py         Stage 5: NumPy statistics, correlation, group comparison, interpretations
  visualize.py          Stage 6: 3 static graphs + 2 animations
  runner.py             Runs stages 1-8 in order, times them, exports outputs
templates/              base layout, animated auth pages, dashboard, dataset, methodology, errors
static/                 Public CSS, JavaScript and logo only
data/raw/               Original Kaggle CSV (unchanged)
data/processed/         Cleaned dataset
outputs/static/         fig1_p95_histogram.png, fig2_spike_ratio_boxplot.png, fig3_p50_vs_p95_scatter.png
outputs/animations/     anim1_daily_p95_trend.html, anim2_provider_latency_by_day.html
outputs/tables/         results.json, cleaning_summary.csv, descriptive_statistics.csv, group_comparison.csv, top_spike_providers.csv
```

---

## Setup and run (Windows PowerShell)

```powershell
# 1. Open the project folder
cd path\to\EDS_[StudentNumber]_[Surname]

# 2. Create and activate a virtual environment
py -m venv venv
venv\Scripts\activate

# 3. Install the tested dependencies
pip install -r requirements.txt

# 4. Configure the secret key
copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
#    Paste the printed value after SECRET_KEY= in .env

# 5. Start the application
py app.py
```

Open **http://127.0.0.1:5000/**. The empty account database (`instance/app.db`) is created
automatically on first run. No accounts are included.

### Using the application

1. **Create an account:** click **Sign Up** and enter an email and a password (at least 8 characters, typed twice).
2. **Sign in:** you are taken to the protected **Dashboard**.
3. **Regenerate the analysis:** click **Run Analysis**. The whole pipeline runs (about 2 seconds) and every
   statistic, graph, animation and table is rebuilt from `data/raw/daily_aggregates.csv`. You can also run
   `python main.py` from the terminal.
4. **Play the animations:** scroll to *Data animations* and use **▶ Play**, **❚❚ Pause** or the day slider.
   Each animation is also saved as a self-contained HTML file in `outputs/animations/`.
5. **Dataset page:** shows the filter, the cleaning summary, a cleaned-data preview and a download link.
6. **Sign out:** click **Sign Out** to end the session and see the animated confirmation. Protected URLs
   such as `/dashboard` then redirect back to Sign In.

### Changing the filter

Edit `UNIQUE_FILTER` in `analysis/config.py` (only after instructor approval), then click **Run Analysis**.

---

## Analysis summary (current outputs)

| Result | Value |
|---|---|
| Median p50 / p95 TTFT | 1,437 ms / 1,826 ms |
| Median spike ratio (p95/p50) | 1.30 |
| p95 skewness | 2.31 (strongly right-skewed) |
| Spearman ρ (p50 vs p95) | 0.92 |
| Median p95: Tokyo vs US Central | 1,774 ms vs 1,923 ms |
| Spike days (p95 ≥ 2 × p50): Tokyo vs US Central | 15.6 % vs 15.8 % |

Statistics use NumPy with `ddof=1` (sample variance and standard deviation). Skewness is the adjusted
Fisher-Pearson G1. Outliers use the 1.5 × IQR rule. Correlation uses Spearman (main) and Pearson.

## Known limitations

- Each row is a daily p50/p95, so spikes shorter than a day are summarised, not seen individually.
- TTFT includes network distance, so regional differences mix geography with provider performance.
- Only 6 model APIs are measured from both regions, and some appear on few days.
- The spike threshold (p95 ≥ 2 × p50) is a project-defined choice.
- Results describe association within this sample, not causation.

## Credits

- Data: LLM Latency Tracker by llmlatency.dev, CC-BY-4.0.
- Application foundation: Laboratory Activity 10 manual, Building Web Applications with Flask (TUP Manila ECE).
- Libraries: Flask, Flask-WTF, Flask-SQLAlchemy, Flask-Login, NumPy, pandas, Matplotlib, Plotly.
