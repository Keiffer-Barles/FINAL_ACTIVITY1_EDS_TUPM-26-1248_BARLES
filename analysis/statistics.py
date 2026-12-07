"""
Stage 5: Analyze. All core statistics are computed with NumPy on the
cleaned, filtered data. Formulas are written out so they match the
Mathematical Framework section of the paper.
"""
import numpy as np
import pandas as pd

from . import config
from .pipeline import PipelineError, flag_outliers


def descriptive_stats(values, ddof: int = config.DDOF) -> dict:
    """Count, mean, median, standard deviation, variance, range, IQR and skewness.

    Variance uses ddof=1 (sample variance): s^2 = sum((x - mean)^2) / (n - 1)
    Skewness is the adjusted Fisher-Pearson coefficient (same as pandas .skew()):
        g1 = m3 / m2^(3/2),  G1 = g1 * sqrt(n (n - 1)) / (n - 2)
    where m2 and m3 are the 2nd and 3rd central moments (divided by n).
    """
    x = np.asarray(values, dtype=float)
    x = x[~np.isnan(x)]
    n = x.size
    if n <= ddof:
        raise PipelineError(f"Not enough observations ({n}) to compute a sample variance.")

    mean = float(np.mean(x))
    q1, median, q3 = (float(v) for v in np.percentile(x, [25, 50, 75]))
    std = float(np.std(x, ddof=ddof))
    var = float(np.var(x, ddof=ddof))

    if n >= 3 and np.std(x) > 0:
        dev = x - mean
        m2, m3 = np.mean(dev ** 2), np.mean(dev ** 3)
        g1 = m3 / m2 ** 1.5
        skew = float(g1 * np.sqrt(n * (n - 1)) / (n - 2))
    else:
        skew = None  # undefined for constant data or fewer than 3 points

    return {"count": int(n), "mean": mean, "median": median, "std": std, "variance": var,
            "min": float(np.min(x)), "max": float(np.max(x)), "range": float(np.ptp(x)),
            "q1": q1, "q3": q3, "iqr": q3 - q1, "skewness": skew,
            "p95": float(np.percentile(x, 95))}


def _ranks(x: np.ndarray) -> np.ndarray:
    """Average ranks (ties share the mean rank), needed for Spearman's rho."""
    return pd.Series(x).rank(method="average").to_numpy()


def correlation(x, y) -> dict:
    """Pearson r (linear) on raw values and Spearman rho (monotonic) on ranks.
    Pearson is undefined when either variable is constant."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.size < 3:
        raise PipelineError("At least 3 paired observations are needed for correlation.")
    if np.std(x) == 0 or np.std(y) == 0:
        return {"pearson_r": None, "spearman_rho": None, "n": int(x.size),
                "note": "One variable is constant, so correlation is undefined."}
    pearson = float(np.corrcoef(x, y)[0, 1])
    spearman = float(np.corrcoef(_ranks(x), _ranks(y))[0, 1])
    log_pearson = float(np.corrcoef(np.log10(x), np.log10(y))[0, 1])
    return {"pearson_r": pearson, "spearman_rho": spearman, "log_pearson_r": log_pearson,
            "n": int(x.size), "note": ""}


def strength(r: float) -> str:
    a = abs(r)
    if a >= 0.8: return "very strong"
    if a >= 0.6: return "strong"
    if a >= 0.4: return "moderate"
    if a >= 0.2: return "weak"
    return "very weak"


def compare_groups(df: pd.DataFrame) -> dict:
    """Per-region statistics for p50, p95 and the spike ratio."""
    groups = {}
    for code, label in config.GROUP_LABELS.items():
        part = df[df[config.GROUP_COLUMN] == code]
        if part.empty:
            raise PipelineError(f"Comparison group '{label}' has no rows after cleaning.")
        groups[code] = {
            "label": label,
            "n": int(len(part)),
            "providers": int(part["provider"].nunique()),
            "days": int(part["date"].nunique()),
            "p50": descriptive_stats(part["p50_ms"]),
            "p95": descriptive_stats(part["p95_ms"]),
            "tail_ratio": descriptive_stats(part["tail_ratio"]),
            "spike_days": int(part["spike_day"].sum()),
            "spike_pct": float(100 * part["spike_day"].mean()),
        }
    return groups


def provider_summary(df: pd.DataFrame, top: int = 10) -> list[dict]:
    """Providers with the largest typical spike ratio (median over days, both regions)."""
    g = (df.groupby("provider")
           .agg(days=("date", "nunique"), median_p50=("p50_ms", "median"),
                median_p95=("p95_ms", "median"), median_ratio=("tail_ratio", "median"),
                spike_pct=("spike_day", "mean"))
           .sort_values("median_ratio", ascending=False).head(top).reset_index())
    g["spike_pct"] = 100 * g["spike_pct"]
    return g.round(2).to_dict(orient="records")


def analyze(df: pd.DataFrame) -> dict:
    """Run every required analysis and build plain-language interpretations
    from the computed numbers (nothing is hard-coded)."""
    desc = {var: descriptive_stats(df[var]) for var in ["p50_ms", "p95_ms", "tail_ratio"]}

    outliers = {}
    for var in ["p95_ms", "tail_ratio"]:
        o = flag_outliers(df[var].to_numpy())
        o.pop("mask")
        outliers[var] = o

    corr = correlation(df["p50_ms"], df["p95_ms"])
    groups = compare_groups(df)
    providers = provider_summary(df)

    a, b = (groups[c] for c in config.GROUP_LABELS)
    diff_p95 = a["p95"]["median"] - b["p95"]["median"]

    total_spikes = int(df["spike_day"].sum())
    by_provider = df.groupby("provider")["spike_day"].agg(["sum", "mean", "count"]).sort_values("sum", ascending=False)
    top_name, top_row = by_provider.index[0], by_provider.iloc[0]
    top_share = 100 * top_row["sum"] / total_spikes if total_spikes else 0.0

    p95 = desc["p95_ms"]
    mean_vs_median = ("higher than" if p95["mean"] > p95["median"] * 1.02 else
                      "lower than" if p95["mean"] < p95["median"] * 0.98 else "close to")
    skew_word = ("strongly right-skewed" if (p95["skewness"] or 0) > 1 else
                 "moderately right-skewed" if (p95["skewness"] or 0) > 0.5 else
                 "roughly symmetric" if abs(p95["skewness"] or 0) <= 0.5 else "left-skewed")
    slower = a if a["p95"]["median"] > b["p95"]["median"] else b
    faster = b if slower is a else a
    rho = corr["spearman_rho"]

    interp = {
        "descriptive": (
            f"Across {p95['count']:,} provider-days, the typical (median) time-to-first-token was "
            f"{desc['p50_ms']['median']:.0f} ms at p50 and {p95['median']:.0f} ms at p95. The p95 mean "
            f"({p95['mean']:.0f} ms) is {mean_vs_median} its median"
            + (", showing that a minority of very slow provider-days pull the average up." if mean_vs_median == "higher than" else ".")
            + f" The p95 standard deviation of {p95['std']:.0f} ms (variance {p95['variance']:,.0f} ms\u00b2) "
            f"shows how much tail latency varies between providers and days."),
        "distribution": (
            f"Tail TTFT is {skew_word} (skewness {p95['skewness']:.2f}). The middle 50 % of p95 values lie "
            f"between {p95['q1']:.0f} and {p95['q3']:.0f} ms (IQR {p95['iqr']:.0f} ms), while the full range "
            f"spans {p95['range']:,.0f} ms. The median spike ratio is {desc['tail_ratio']['median']:.2f}: on a "
            f"typical day the 95th-percentile request waited about {desc['tail_ratio']['median']:.1f} times as "
            f"long for its first token as the median request."),
        "outliers": (
            f"The IQR rule (k = {config.IQR_MULTIPLIER}) flagged {outliers['p95_ms']['flagged']:,} provider-days "
            f"({outliers['p95_ms']['flagged_pct']:.1f} %) with p95 above {outliers['p95_ms']['upper_fence']:,.0f} ms "
            f"and {outliers['tail_ratio']['flagged']:,} ({outliers['tail_ratio']['flagged_pct']:.1f} %) with a spike "
            f"ratio above {outliers['tail_ratio']['upper_fence']:.2f}. They are kept in the analysis: they may be "
            f"real provider incidents, overload or routing changes, and a statistical flag alone does not prove "
            f"a fault."),
        "correlation": (
            f"p50 and p95 TTFT show a {strength(rho)} positive monotonic association (Spearman rho = {rho:.2f}; "
            f"Pearson r = {corr['pearson_r']:.2f}). Providers that are slow at the median tend to be slow in the "
            f"tail too, but the relationship is not perfect, so a provider with a fast median can still produce "
            f"large spikes. This is an association, not evidence that one causes the other."),
        "groups": (
            f"Median p95 TTFT was {a['p95']['median']:.0f} ms from {a['label']} (n = {a['n']}) and "
            f"{b['p95']['median']:.0f} ms from {b['label']} (n = {b['n']}), so probes from {slower['label']} "
            f"waited about {abs(diff_p95):.0f} ms longer in the tail than probes from {faster['label']}. Spike days "
            f"(p95 \u2265 {config.SPIKE_RATIO_THRESHOLD:g} \u00d7 p50) were {a['spike_pct']:.1f} % of {a['label']} "
            f"provider-days and {b['spike_pct']:.1f} % of {b['label']} provider-days. These differences describe "
            f"this sample only; they combine network distance to each provider's servers with provider load."),
        "providers": (
            f"Spikes are not spread evenly: {top_name} accounts for {int(top_row['sum'])} of the "
            f"{total_spikes} spike days ({top_share:.0f} %) and was a spike day on {100 * top_row['mean']:.0f} % "
            f"of its {int(top_row['count'])} provider-days. Providers also appear on different numbers of days "
            f"because some were added to or removed from the tracker during the period, so per-provider "
            f"results with few days are less certain."),
    }

    return {"descriptive": desc, "outliers": outliers, "correlation": corr,
            "groups": groups, "providers": providers, "interpretation": interp}
