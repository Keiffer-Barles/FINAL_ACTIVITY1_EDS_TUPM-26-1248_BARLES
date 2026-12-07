"""Optional command-line pipeline runner (the Flask app's Run Analysis button does the same).

Usage:  python main.py
"""
from analysis import PipelineError, run_pipeline

if __name__ == "__main__":
    try:
        r = run_pipeline()
    except PipelineError as exc:
        print("Pipeline stopped:", exc)
        raise SystemExit(1)
    print(f"Analysed {r['subset']['rows']:,} rows "
          f"({r['subset']['providers']} providers, {r['subset']['days']} days).")
    print("Timings (s):", r["timings_seconds"])
    print("Outputs written to outputs/ and data/processed/.")
