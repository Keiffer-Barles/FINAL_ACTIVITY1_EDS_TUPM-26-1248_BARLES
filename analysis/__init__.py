"""AIP-01 Inference Latency Spikes: data pipeline package.

pipeline.py   - Stages 1-4: load, standardize, filter, clean (+ IQR outlier flags)
statistics.py - Stage 5: NumPy descriptive statistics, correlation, group comparison
visualize.py  - Stage 6: 3 static Matplotlib graphs + 2 Plotly animations
runner.py     - Stages 1-8 in order, timing and export of all outputs
"""
from .pipeline import PipelineError
from .runner import load_preview, load_results, run_pipeline
