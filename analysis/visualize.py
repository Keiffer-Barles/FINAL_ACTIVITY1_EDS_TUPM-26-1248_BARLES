"""
Stage 6: Visualize. Three static graphs (Matplotlib, PNG) and two data
animations (Plotly, self-contained HTML with Play/Pause), all generated from
the same cleaned, filtered DataFrame used for the statistics.
"""
import matplotlib
matplotlib.use("Agg")  # no screen needed: the server renders files
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import config

COLORS = {"ap-tokyo": "#C2410C", "us-central": "#1D4ED8"}
LABEL = config.GROUP_LABELS

STATIC_FILES = {
    "histogram": "fig1_p95_histogram.png",
    "boxplot": "fig2_spike_ratio_boxplot.png",
    "scatter": "fig3_p50_vs_p95_scatter.png",
}
ANIMATION_FILES = {
    "trend": "anim1_daily_p95_trend.html",
    "providers": "anim2_provider_latency_by_day.html",
}


def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=13, fontweight="bold", loc="left")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, linestyle="--", alpha=0.35)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def _plain_log_ticks(axis, lo, hi):
    """Readable tick labels (500, 1,000, 2,000 ...) on a log-scale axis."""
    candidates = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000]
    ticks = [t for t in candidates if lo <= t <= hi]
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_minor_locator(NullLocator())
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))


def make_static_plots(df: pd.DataFrame, out_dir=config.OUTPUT_STATIC) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    n = len(df)

    # Figure 1 - Histogram: how are tail latencies distributed?
    fig, ax = plt.subplots(figsize=(9, 5.2))
    bins = np.logspace(np.log10(df["p95_ms"].min()), np.log10(df["p95_ms"].max()), 45)
    for code in config.GROUP_LABELS:
        vals = df.loc[df["region"] == code, "p95_ms"]
        ax.hist(vals, bins=bins, alpha=0.55, color=COLORS[code], edgecolor="white",
                label=f"{LABEL[code]} (n = {len(vals):,})")
    ax.set_xscale("log")
    _plain_log_ticks(ax.xaxis, bins[0], bins[-1])
    _style(ax, "Distribution of daily p95 time-to-first-token", "p95 TTFT (ms, log scale)",
           "Number of provider-days")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / STATIC_FILES["histogram"], dpi=150)
    plt.close(fig)

    # Figure 2 - Boxplot: do latency spikes differ by region?
    fig, ax = plt.subplots(figsize=(8, 5.2))
    data = [df.loc[df["region"] == c, "tail_ratio"].to_numpy() for c in config.GROUP_LABELS]
    bp = ax.boxplot(data, patch_artist=True, widths=0.5,
                    flierprops=dict(marker="o", markersize=3, alpha=0.35))
    ax.set_xticks(range(1, len(data) + 1), [LABEL[c] for c in config.GROUP_LABELS])
    for patch, code in zip(bp["boxes"], config.GROUP_LABELS):
        patch.set_facecolor(COLORS[code]); patch.set_alpha(0.55)
    for median in bp["medians"]:
        median.set_color("black"); median.set_linewidth(1.8)
    ax.axhline(config.SPIKE_RATIO_THRESHOLD, color="#B91C1C", linestyle=":", linewidth=1.5,
               label=f"Spike threshold (p95 = {config.SPIKE_RATIO_THRESHOLD:g} x p50)")
    ax.set_ylim(0.9, max(np.max(d) for d in data) * 1.08)
    _style(ax, "Spike ratio (p95 / p50) by probe region", "Probe region",
           "Spike ratio p95 / p50 (unitless)")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(out_dir / STATIC_FILES["boxplot"], dpi=150)
    plt.close(fig)

    # Figure 3 - Scatter: how does the tail relate to the median?
    fig, ax = plt.subplots(figsize=(8.5, 6))
    for code in config.GROUP_LABELS:
        part = df[df["region"] == code]
        ax.scatter(part["p50_ms"], part["p95_ms"], s=7, alpha=0.3, color=COLORS[code],
                   label=LABEL[code], edgecolors="none")
    lo = min(df["p50_ms"].min(), df["p95_ms"].min()) * 0.8
    hi = max(df["p50_ms"].max(), df["p95_ms"].max()) * 1.2
    line = np.array([lo, hi])
    ax.plot(line, line, color="gray", linewidth=1, label="p95 = p50")
    ax.plot(line, config.SPIKE_RATIO_THRESHOLD * line, color="#B91C1C", linestyle=":",
            linewidth=1.5, label=f"p95 = {config.SPIKE_RATIO_THRESHOLD:g} x p50 (spike)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    _plain_log_ticks(ax.xaxis, lo, hi); _plain_log_ticks(ax.yaxis, lo, hi)
    _style(ax, f"Median vs tail latency per provider-day (n = {n:,})",
           "p50 TTFT (ms, log scale)", "p95 TTFT (ms, log scale)")
    ax.legend(frameon=False, markerscale=3)
    fig.tight_layout()
    fig.savefig(out_dir / STATIC_FILES["scatter"], dpi=150)
    plt.close(fig)

    return dict(STATIC_FILES)


def make_animations(df: pd.DataFrame, out_dir=config.OUTPUT_ANIMATIONS) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Animation 1 - day-by-day reveal of the daily median p95 for each region.
    daily = (df.groupby(["date", "region"])
               .agg(median_p95=("p95_ms", "median"), spike_pct=("spike_day", "mean"))
               .reset_index())
    daily["spike_pct"] *= 100
    days = sorted(daily["date"].unique())
    y_max = daily["median_p95"].max() * 1.15

    def traces_until(k):
        shown = daily[daily["date"] <= days[k]]
        return [go.Scatter(x=shown.loc[shown.region == c, "date"],
                           y=shown.loc[shown.region == c, "median_p95"],
                           mode="lines+markers", name=LABEL[c],
                           line=dict(color=COLORS[c], width=2.5), marker=dict(size=4),
                           customdata=shown.loc[shown.region == c, ["spike_pct"]],
                           hovertemplate="%{x|%Y-%m-%d}<br>Median p95: %{y:.0f} ms"
                                         "<br>Spike days: %{customdata[0]:.1f} %<extra>"
                                         + LABEL[c] + "</extra>")
                for c in config.GROUP_LABELS]

    frames = [go.Frame(data=traces_until(k), name=pd.Timestamp(d).strftime("%Y-%m-%d"))
              for k, d in enumerate(days)]
    fig1 = go.Figure(data=traces_until(0), frames=frames)
    fig1.update_layout(
        title="Daily median p95 time-to-first-token by probe region (frame = calendar day)",
        xaxis=dict(title="Date (UTC)", range=[days[0], days[-1]]),
        yaxis=dict(title="Median p95 TTFT across providers (ms)", range=[0, y_max]),
        template="plotly_white", height=520, margin=dict(t=70, b=120),
        legend=dict(orientation="h", y=1.08, x=0),
        updatemenus=[dict(type="buttons", direction="left", x=0, y=-0.18, xanchor="left",
                          buttons=[dict(label="▶ Play", method="animate",
                                        args=[None, dict(frame=dict(duration=120, redraw=True),
                                                         transition=dict(duration=0),
                                                         fromcurrent=True)]),
                                   dict(label="❚❚ Pause", method="animate",
                                        args=[[None], dict(frame=dict(duration=0, redraw=False),
                                                           mode="immediate")])])],
        sliders=[dict(active=0, x=0.18, y=-0.12, len=0.82, currentvalue=dict(prefix="Day: "),
                      steps=[dict(label=f.name, method="animate",
                                  args=[[f.name], dict(frame=dict(duration=0, redraw=True),
                                                       mode="immediate")])
                             for f in frames])])
    fig1.write_html(out_dir / ANIMATION_FILES["trend"], include_plotlyjs=True, full_html=True,
                    auto_play=False)

    # Animation 2 - every provider's p50 vs p95, one frame per day.
    anim = df.copy()
    anim["day"] = anim["date"].dt.strftime("%Y-%m-%d")
    anim["Region"] = anim["region"].map(LABEL)
    lo = np.log10(min(anim["p50_ms"].min(), anim["p95_ms"].min()) * 0.8)
    hi = np.log10(max(anim["p50_ms"].max(), anim["p95_ms"].max()) * 1.2)
    fig2 = px.scatter(anim.sort_values("day"), x="p50_ms", y="p95_ms", color="Region",
                      animation_frame="day", animation_group="provider",
                      hover_name="provider", log_x=True, log_y=True,
                      range_x=[10 ** lo, 10 ** hi], range_y=[10 ** lo, 10 ** hi],
                      color_discrete_map={LABEL[c]: COLORS[c] for c in config.GROUP_LABELS},
                      hover_data={"tail_ratio": ":.2f", "success_pct": True, "day": False},
                      labels={"p50_ms": "p50 TTFT (ms, log)", "p95_ms": "p95 TTFT (ms, log)",
                              "tail_ratio": "Spike ratio", "success_pct": "Probe success (%)"},
                      title="Provider p50 vs p95 time-to-first-token, one frame per day "
                            "(points above the dotted line are spike days)",
                      template="plotly_white", height=560)
    line = [10 ** lo, 10 ** hi]
    for y_mult, name, dash, color in [(1, "p95 = p50", "solid", "gray"),
                                      (config.SPIKE_RATIO_THRESHOLD,
                                       f"p95 = {config.SPIKE_RATIO_THRESHOLD:g} x p50", "dot", "#B91C1C")]:
        fig2.add_trace(go.Scatter(x=line, y=[v * y_mult for v in line], mode="lines", name=name,
                                  line=dict(color=color, dash=dash, width=1.5), hoverinfo="skip"))
    fig2.update_traces(marker=dict(size=9, opacity=0.75), selector=dict(mode="markers"))
    fig2.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 250
    fig2.layout.updatemenus[0].buttons[0].label = "▶ Play"
    fig2.layout.updatemenus[0].buttons[1].label = "❚❚ Pause"
    fig2.layout.sliders[0].currentvalue.prefix = "Day: "
    fig2.write_html(out_dir / ANIMATION_FILES["providers"], include_plotlyjs=True, full_html=True,
                    auto_play=False)

    return dict(ANIMATION_FILES)
