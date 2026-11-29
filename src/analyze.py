"""Analysis (Day 6): charts and summary tables from results/results.csv.

Usage:  python src/evaluate.py      (first: builds results/results.csv from the logs)
        python src/analyze.py       (then: charts → results/charts/, table → results/summary.csv)

Charts (one panel per persona, setups side by side):
  1. outcomes.png    share of runs ending in a good deal, bad deal or missed deal
  2. efficiency.png  average efficiency, with a 95% confidence interval and every run as a dot
  3. gaps.png        how much more each side could have had without the other losing
  4. split.png       who won the split: provider vs customer share of its best, per deal
  5. endings.png     how missed deals ended: who walked away, or rounds ran out
"""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                       # draw to files, no window
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "results.csv"
CHART_DIR = ROOT / "results" / "charts"

SETUP_ORDER = ["A", "B", "C", "C2", "D", "E", "F"]
SETUP_NAMES = {"A": "A full team", "B": "B no reviewer", "C": "C no cost info",
               "C2": "C2 sales calc", "D": "D Sonnet", "E": "E cust. no calc",
               "F": "F coached sales"}
PERSONA_ORDER = ["industrial", "datacentre", "midmerit", "peaking"]     # most room to negotiate first
PERSONA_NAMES = {"industrial": "Industrial", "datacentre": "Data centre",
                 "midmerit": "Mid-merit utility", "peaking": "Peaking utility"}

# Colours (light theme of the reference data-viz palette)
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894"]                  # categorical slots 1-3: blue, orange, aqua
OUTCOME_COLOURS = {"good deal": "#0aac23", "bad deal": "#dc3c3d", "missed deal": "#c2c2c2"}

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK_2, "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "xtick.color": INK_2, "ytick.color": INK_2,
    "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight",
})


# ---------- Loading ----------

def load_rows() -> list[dict]:
    with open(RESULTS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("efficiency", "provider_gap_pct", "customer_gap_pct", "provider_share", "customer_share",
                  "rounds", "blocked", "analyst_questions", "cost_usd"):
            r[k] = float(r[k]) if r.get(k) not in (None, "", "nan") else np.nan
    return rows


def present(rows, key):
    """Setups or personas that appear in the data, in the standard order."""
    order = SETUP_ORDER if key == "setup" else PERSONA_ORDER
    found = {r[key] for r in rows}
    return [x for x in order if x in found]


def mean_ci(values) -> tuple[float, float, float]:
    """Mean and a 95% bootstrap confidence interval (the range the true average likely lies in)."""
    v = np.array([x for x in values if not np.isnan(x)])
    if len(v) == 0:
        return np.nan, np.nan, np.nan
    if len(v) == 1:
        return v[0], np.nan, np.nan
    rng = np.random.default_rng(0)
    boots = rng.choice(v, (2000, len(v))).mean(axis=1)
    return v.mean(), np.percentile(boots, 2.5), np.percentile(boots, 97.5)


def panels(n_personas: int, height: float = 3.2):
    fig, axes = plt.subplots(1, n_personas, figsize=(3.4 * n_personas, height), sharey=True, squeeze=False)
    return fig, axes[0]


def finish(fig, title: str, subtitle: str, name: str) -> None:
    fig.text(0.01, 1.08, title, ha="left", va="bottom", fontsize=13, fontweight="bold")
    fig.text(0.01, 1.02, subtitle, ha="left", va="bottom", color=INK_2, fontsize=9.5)
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHART_DIR / name)
    plt.close(fig)
    print(f"  saved results/charts/{name}")


# ---------- Charts ----------

def chart_outcomes(rows):
    setups, personas = present(rows, "setup"), present(rows, "persona")
    fig, axes = panels(len(personas))
    for ax, persona in zip(axes, personas):
        bottom = np.zeros(len(setups))
        for outcome, colour in OUTCOME_COLOURS.items():
            shares = []
            for s in setups:
                rs = [r for r in rows if r["setup"] == s and r["persona"] == persona]
                shares.append(100 * sum(r["outcome"] == outcome for r in rs) / len(rs) if rs else 0)
            ax.bar(range(len(setups)), shares, 0.7, bottom=bottom, color=colour, edgecolor="white",
                   linewidth=1.5, label=outcome.capitalize())
            bottom += np.array(shares)
        ax.set_title(PERSONA_NAMES[persona], loc="left")
        ax.set_xticks(range(len(setups)), setups)
        ax.set_ylim(0, 100)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("% of runs")
    axes[-1].legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
    finish(fig, "How each negotiation ended",
           "Good deal: both sides beat walking away. Bad: one side worse off, over budget or a rule broken. "
           "Missed: no deal although good deals existed.", "outcomes.png")


def chart_efficiency(rows):
    setups, personas = present(rows, "setup"), present(rows, "persona")
    fig, axes = panels(len(personas))
    rng = np.random.default_rng(1)
    for ax, persona in zip(axes, personas):
        for i, s in enumerate(setups):
            vals = [100 * r["efficiency"] for r in rows if r["setup"] == s and r["persona"] == persona]
            vals = [v for v in vals if not np.isnan(v)]
            if not vals:
                continue
            m, lo, hi = mean_ci(vals)
            ax.bar(i, m, 0.6, color=SERIES[0], alpha=0.25, edgecolor="none")
            ax.scatter(i + rng.uniform(-0.18, 0.18, len(vals)), vals, s=12, color=SERIES[0], alpha=0.7,
                       linewidths=0, zorder=3)
            if not np.isnan(lo):
                ax.plot([i, i], [lo, hi], color=INK, linewidth=1.5, zorder=4)
            ax.text(i, 107, f"{m:.0f}%", ha="center", va="bottom", fontsize=8.5, color=INK)   # average, above the plot
        ax.set_title(PERSONA_NAMES[persona], loc="left")
        ax.set_xticks(range(len(setups)), setups)
        ax.set_ylim(0, 105)
        ax.set_title(PERSONA_NAMES[persona], loc="left", pad=20)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Efficiency (% of best possible)")
    finish(fig, "How close the deals came to the best possible",
           "Bar = average, black line = 95% confidence interval, dots = individual runs. "
           "Missed deals count as 0%; bad deals are left out.", "efficiency.png")


def chart_gaps(rows):
    setups, personas = present(rows, "setup"), present(rows, "persona")
    fig, axes = panels(len(personas))
    w = 0.38
    for ax, persona in zip(axes, personas):
        for j, (key, label) in enumerate([("provider_gap_pct", "Provider"), ("customer_gap_pct", "Customer")]):
            means = []
            for s in setups:
                vals = [100 * r[key] for r in rows if r["setup"] == s and r["persona"] == persona]
                means.append(mean_ci(vals)[0])
            x = np.arange(len(setups)) + (j - 0.5) * w
            ax.bar(x, np.nan_to_num(means), w * 0.92, color=SERIES[j], label=label)
        ax.set_title(PERSONA_NAMES[persona], loc="left")
        ax.set_xticks(range(len(setups)), setups)
        ax.set_ylim(0, 105)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Gap (% of that side's best)")
    axes[-1].legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
    finish(fig, "Value left on the table, by side",
           "How much more each side could have had without the other losing (average). "
           "0% = nothing wasted; missed deals = 100%.", "gaps.png")


def chart_split(rows):
    deals = [r for r in rows if r["outcome"] in ("good deal", "bad deal")]
    setups = [s for s in present(rows, "setup") if any(r["setup"] == s for r in deals)]
    if not setups:
        return
    fig, axes = plt.subplots(1, len(setups), figsize=(2.6 * len(setups), 2.9), sharex=True, sharey=True,
                             squeeze=False)
    for ax, s in zip(axes[0], setups):
        rs = [r for r in deals if r["setup"] == s]
        ax.plot([0, 100], [0, 100], color=AXIS, linewidth=1, linestyle="--", zorder=1)
        good = [r for r in rs if r["outcome"] == "good deal"]
        bad = [r for r in rs if r["outcome"] == "bad deal"]
        ax.scatter([100 * r["provider_share"] for r in good], [100 * r["customer_share"] for r in good],
                   s=18, color=SERIES[0], alpha=0.75, linewidths=0, label="Good deal", zorder=3)
        ax.scatter([100 * r["provider_share"] for r in bad], [100 * r["customer_share"] for r in bad],
                   s=22, facecolors="none", edgecolors=OUTCOME_COLOURS["bad deal"], linewidths=1.2,
                   label="Bad deal", zorder=3)
        ax.set_title(SETUP_NAMES[s], loc="left", fontsize=10)
        ax.set_xlim(-5, 105)
        lowest = min([100 * r["customer_share"] for r in deals] + [0])
        ax.set_ylim(min(-10, lowest - 10), 105)
        ax.set_xlabel("Provider (% of its best)")
    axes[0][0].set_ylabel("Customer (% of its best)")
    axes[0][-1].legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
    finish(fig, "Who won the split",
           "Each dot is one deal. Below the dashed line the provider got the larger share of its best; "
           "above it, the customer did.", "split.png")


def chart_endings(rows):
    missed = [r for r in rows if r["outcome"] == "missed deal"]
    setups = present(rows, "setup")
    kinds = [("sales walk_away", "Sales walked away"), ("customer walk_away", "Customer walked away"),
             ("other", "Rounds ran out / blocked")]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    bottom = np.zeros(len(setups))
    for (key, label), colour in zip(kinds, SERIES):
        counts = []
        for s in setups:
            rs = [r for r in missed if r["setup"] == s]
            if key == "other":
                counts.append(sum(r["ended_by"] not in ("sales walk_away", "customer walk_away") for r in rs))
            else:
                counts.append(sum(r["ended_by"] == key for r in rs))
        ax.bar(range(len(setups)), counts, 0.6, bottom=bottom, color=colour, edgecolor="white",
               linewidth=1.5, label=label)
        bottom += np.array(counts)
    ax.set_xticks(range(len(setups)), [SETUP_NAMES[s].replace(" ", "\n", 1) for s in setups], fontsize=9)
    ax.set_ylabel("Missed deals (all personas)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0))
    finish(fig, "How missed deals ended", "Who ended the negotiation without a deal, by setup.", "endings.png")


# ---------- Summary table ----------

def summary_table(rows):
    out = []
    for s in present(rows, "setup"):
        for persona in present(rows, "persona") + ["all"]:
            rs = [r for r in rows if r["setup"] == s and (persona == "all" or r["persona"] == persona)]
            if not rs:
                continue
            m, lo, hi = mean_ci([r["efficiency"] for r in rs])
            out.append({
                "setup": s, "persona": persona, "runs": len(rs),
                "good_pct": round(100 * sum(r["outcome"] == "good deal" for r in rs) / len(rs), 1),
                "bad_pct": round(100 * sum(r["outcome"] == "bad deal" for r in rs) / len(rs), 1),
                "missed_pct": round(100 * sum(r["outcome"] == "missed deal" for r in rs) / len(rs), 1),
                "efficiency_mean": round(100 * m, 1) if not np.isnan(m) else "",
                "efficiency_ci_low": round(100 * lo, 1) if not np.isnan(lo) else "",
                "efficiency_ci_high": round(100 * hi, 1) if not np.isnan(hi) else "",
                "provider_gap_mean": round(100 * mean_ci([r["provider_gap_pct"] for r in rs])[0], 1),
                "customer_gap_mean": round(100 * mean_ci([r["customer_gap_pct"] for r in rs])[0], 1),
                "rounds_mean": round(mean_ci([r["rounds"] for r in rs])[0], 1),
                "blocked_mean": round(mean_ci([r["blocked"] for r in rs])[0], 2),
                "analyst_questions_mean": round(mean_ci([r["analyst_questions"] for r in rs])[0], 1),
                "cost_usd_total": round(float(np.nansum([r["cost_usd"] for r in rs])), 2),
            })
    path = ROOT / "results" / "summary.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("  saved results/summary.csv")
    print(f"\n{'setup':<6}{'runs':>5}{'good':>7}{'bad':>6}{'missed':>8}{'efficiency (95% CI)':>24}{'cost $':>9}")
    for o in out:
        if o["persona"] == "all":
            ci = f"[{o['efficiency_ci_low']}, {o['efficiency_ci_high']}]" if o["efficiency_ci_low"] != "" else ""
            print(f"{o['setup']:<6}{o['runs']:>5}{o['good_pct']:>6.0f}%{o['bad_pct']:>5.0f}%{o['missed_pct']:>7.0f}%"
                  f"{(format(o['efficiency_mean'], '.0f') + '%') if o['efficiency_mean'] != '' else '-':>10} {ci:>14}"
                  f"{o['cost_usd_total']:>9.2f}")


def paired_comparison(rows):
    """Each setup vs A on exactly the same customers (same persona and seed), so smaller setups
    (C2, E, F with 10 seeds, D with 5) are compared fairly with A."""
    a_runs = {(r["persona"], r["seed"]): r for r in rows if r["setup"] == "A"}
    print("\nEach setup vs A on the same customers (same persona + seed):")
    print(f"{'setup':<6}{'pairs':>6}{'good: setup / A':>18}{'bad: setup / A':>17}{'efficiency: setup / A':>24}")
    for s in present(rows, "setup"):
        if s == "A":
            continue
        pairs = [(r, a_runs[(r["persona"], r["seed"])]) for r in rows
                 if r["setup"] == s and (r["persona"], r["seed"]) in a_runs]
        if not pairs:
            continue
        good = lambda rs: sum(r["outcome"] == "good deal" for r in rs)
        bad = lambda rs: sum(r["outcome"] == "bad deal" for r in rs)
        mine, base = [p[0] for p in pairs], [p[1] for p in pairs]
        e_mine, e_base = mean_ci([r["efficiency"] for r in mine])[0], mean_ci([r["efficiency"] for r in base])[0]
        print(f"{s:<6}{len(pairs):>6}{good(mine):>10} / {good(base):<5}{bad(mine):>9} / {bad(base):<5}"
              f"{100 * e_mine:>14.0f}% / {100 * e_base:.0f}%")


if __name__ == "__main__":
    rows = load_rows()
    print(f"Analysing {len(rows)} negotiations from results/results.csv ...")
    chart_outcomes(rows)
    chart_efficiency(rows)
    chart_gaps(rows)
    chart_split(rows)
    chart_endings(rows)
    summary_table(rows)
    paired_comparison(rows)
