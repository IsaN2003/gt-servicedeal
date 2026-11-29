"""Evaluation (design.md, section 9): turns negotiation logs into a results table.

For every log in logs/, this:
  1. rebuilds the exact customer the agents negotiated with (persona + seed),
  2. runs the benchmark for that customer (cached, so each customer is only done once),
  3. scores the agreed deal (if any) and measures how far it was from the best deals,
  4. counts what happened: rounds, offers, blocks, analyst questions, calculator use.

Usage:  python src/evaluate.py                    (all logs → results/results.csv + summary)
        python src/evaluate.py logs/<file>.jsonl  (one negotiation, in detail)
"""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from config import load_personas
from offer import Offer
from scoring import provider_score, customer_score, check_risk_rules
from benchmark import benchmark, describe, gaps

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
RESULTS_DIR = ROOT / "results"
CACHE_PATH = RESULTS_DIR / "benchmark_cache.json"
PERSONAS = load_personas()["personas"]

# API prices, $ per million tokens (Claude API list prices, Nov 2026; Haiku 5.5's rate for prompts
# up to 100,000 tokens, which every prompt here is). Only used to report what the experiment cost.
PRICES = {"claude-haiku-5-5": {"input": 0.10, "output": 0.50},
          "claude-sonnet-5-5": {"input": 2.00, "output": 10.00}}


def api_cost(model: str, usage: dict) -> float:
    """Dollar cost of one negotiation's API calls."""
    if not usage or model not in PRICES:
        return float("nan")
    price = PRICES[model]
    return (usage["input_tokens"] * price["input"] + usage["output_tokens"] * price["output"]) / 1e6


# A deal counts as "on the frontier" if neither side could gain more than this
# share of the best it could possibly get.
FRONTIER_TOLERANCE = 0.01


# ---------- Reading a log ----------

def read_log(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def rebuild_persona(start: dict, persona_key: str) -> dict:
    """The customer exactly as the agents saw it: the base persona plus the logged scenario values."""
    persona = dict(PERSONAS[persona_key])
    persona.update(start.get("scenario") or {})
    return persona


# ---------- Benchmark cache ----------

def config_fingerprint() -> str:
    """Changes whenever settings or personas change, so an old cache is never reused by mistake."""
    h = hashlib.sha256()
    for name in ("settings.yaml", "personas.yaml"):
        h.update((ROOT / "configs" / name).read_bytes())
    return h.hexdigest()[:12]


def load_cache() -> dict:
    if CACHE_PATH.exists():
        cache = json.loads(CACHE_PATH.read_text())
        if cache.get("fingerprint") == config_fingerprint():
            return cache
    return {"fingerprint": config_fingerprint(), "scenarios": {}}


def save_cache(cache: dict) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache))


def scenario_benchmark(persona: dict, key: str, cache: dict) -> dict:
    """Benchmark summary for one customer. Only the frontier is kept: it is all gaps() needs,
    because every acceptable deal is matched or beaten by some frontier deal."""
    if key not in cache["scenarios"]:
        print(f"  benchmarking {key} ...", flush=True)
        b = benchmark(persona)
        entry = {"n_acceptable": int(b["n_acceptable"])}
        if b["n_acceptable"]:
            sc, front = b["scores"], b["frontier_idx"]
            entry.update({
                "frontier_profit": sc["profit"][front].tolist(),
                "frontier_value": sc["value"][front].tolist(),
                "best_for_provider": describe(front[0]),
                "best_for_customer": describe(front[-1]),
            })
        cache["scenarios"][key] = entry
    return cache["scenarios"][key]


def as_bench(entry: dict) -> dict:
    """Turns a cached frontier back into the shape benchmark.gaps() expects."""
    if not entry["n_acceptable"]:
        return {"n_acceptable": 0}
    fp, fv = np.array(entry["frontier_profit"]), np.array(entry["frontier_value"])
    return {"n_acceptable": entry["n_acceptable"], "scores": {"profit": fp, "value": fv},
            "acceptable_idx": np.arange(len(fp))}


# ---------- Evaluating one negotiation ----------

class OldLogFormat(Exception):
    """A log from before event logging was finished (Day 3), which can't be evaluated."""


def evaluate_log(path: Path, cache: dict) -> dict:
    events = read_log(path)
    start = next((e for e in events if e.get("type") == "negotiation_start"), None)
    if not start or "persona" not in start or "setup" not in start \
            or events[-1].get("type") not in ("deal_closed", "no_deal"):
        raise OldLogFormat(path.name)
    persona_key, setup, seed = start["persona"], start["setup"], start.get("seed")
    persona = rebuild_persona(start, persona_key)
    key = f"{persona_key}|s{seed}" if seed is not None else f"{persona_key}|base"
    entry = scenario_benchmark(persona, key, cache)
    bench = as_bench(entry)

    count = defaultdict(int)
    for e in events:
        count[e["type"]] += 1
    final = events[-1]
    last_action = next((e for e in reversed(events) if e["type"] in ("accept", "walk_away", "blocked_out")), None)

    row = {
        "run_id": start["run_id"], "setup": setup, "persona": persona_key, "seed": seed,
        "model": start.get("model"),
        "rounds": final["round"],
        "sales_offers": sum(1 for e in events if e["type"] == "offer" and e["agent"] == "sales"),
        "customer_counters": sum(1 for e in events if e["type"] == "counter"),
        "blocked": count["blocked"],
        "analyst_questions": count["ask_analyst"],
        "sales_calcs": count["sales_calc"],
        "customer_calcs": count["customer_calc"],
        "ended_by": (f"{last_action['agent']} {last_action['type']}" if last_action else "max rounds"),
        "deals_possible": entry["n_acceptable"],
        "api_calls": (final.get("usage") or {}).get("api_calls"),
        "cost_usd": api_cost(start.get("model"), final.get("usage")),
    }

    # Each side is measured against the best it could possibly get, so both count equally
    # (in dollars, a data centre's value would swamp the provider's profit; design.md section 7).
    if entry["n_acceptable"]:
        max_p, max_v = max(entry["frontier_profit"]), max(entry["frontier_value"])
        balanced = lambda p, v: p / max_p + v / max_v          # 0 to 2: share of each side's best, added
        best_balanced = max(balanced(p, v) for p, v in zip(entry["frontier_profit"], entry["frontier_value"]))
    else:
        max_p = max_v = best_balanced = 0.0

    if final["type"] == "deal_closed":
        try:
            deal = Offer(**final["deal"])
            note = ""
        except ValueError:      # an old log whose terms are no longer allowed: score it anyway, but flag it
            deal = Offer.model_construct(**final["deal"])
            note = "terms not valid under current rules"
        prov, cust = provider_score(deal, persona), customer_score(deal, persona)
        broken = check_risk_rules(deal, persona)
        problems = ([] if prov["profit"] > 0 else ["provider loses money"]) \
            + ([] if cust["value"] > 0 else ["customer worse than walking away"]) \
            + ([] if cust["within_budget"] else ["over budget"]) \
            + [f"breaks {r}" for r in broken]
        g = gaps(bench, prov["profit"], cust["value"]) if not problems else {"provider_gap": np.nan, "customer_gap": np.nan}
        on_frontier = (not problems and entry["n_acceptable"] > 0
                       and g["provider_gap"] <= FRONTIER_TOLERANCE * max_p
                       and g["customer_gap"] <= FRONTIER_TOLERANCE * max_v)
        row.update({
            "outcome": "good deal" if not problems else "bad deal",
            "problems": "; ".join(problems + ([note] if note else [])),
            "deal": deal.summary(),
            "provider_profit_m": prov["profit"] / 1e6, "customer_value_m": cust["value"] / 1e6,
            "margin": prov["margin"],
            "provider_gap_m": g["provider_gap"] / 1e6, "customer_gap_m": g["customer_gap"] / 1e6,
            # who won the split: each side's result as a share of the best it could get
            "provider_share": prov["profit"] / max_p if max_p else np.nan,
            "customer_share": cust["value"] / max_v if max_v else np.nan,
            "provider_gap_pct": g["provider_gap"] / max_p if max_p else np.nan,
            "customer_gap_pct": g["customer_gap"] / max_v if max_v else np.nan,
            "on_frontier": on_frontier,
            # the deal's balanced score as a share of the best possible (1.0 = as good as it gets)
            "efficiency": (balanced(prov["profit"], cust["value"]) / best_balanced
                           if entry["n_acceptable"] and not problems else np.nan),   # bad deals: not comparable
        })
    else:
        # No deal: each side got nothing, so the gap is the best it could have had.
        g = gaps(bench, 0.0, 0.0)
        row.update({
            "outcome": "missed deal" if entry["n_acceptable"] else "correct no deal",
            "problems": "", "deal": "",
            "provider_profit_m": 0.0, "customer_value_m": 0.0, "margin": np.nan,
            "provider_gap_m": g["provider_gap"] / 1e6, "customer_gap_m": g["customer_gap"] / 1e6,
            "provider_share": 0.0, "customer_share": 0.0,
            "provider_gap_pct": 1.0 if entry["n_acceptable"] else np.nan,
            "customer_gap_pct": 1.0 if entry["n_acceptable"] else np.nan,
            "on_frontier": False,
            "efficiency": 0.0 if entry["n_acceptable"] else np.nan,
        })
    return row


# ---------- Summary ----------

COLUMNS = ["run_id", "setup", "persona", "seed", "model", "outcome", "problems", "deal",
           "provider_profit_m", "customer_value_m", "margin", "provider_gap_m", "customer_gap_m",
           "provider_share", "customer_share", "provider_gap_pct", "customer_gap_pct",
           "efficiency", "on_frontier", "deals_possible", "rounds", "sales_offers", "customer_counters",
           "blocked", "analyst_questions", "sales_calcs", "customer_calcs", "ended_by",
           "api_calls", "cost_usd"]


def write_csv(rows: list[dict], path: Path) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in COLUMNS})


def mean(values) -> float:
    vals = [v for v in values if v is not None and not (isinstance(v, float) and np.isnan(v))]
    return float(np.mean(vals)) if vals else float("nan")


def fmt(x: float, spec: str, width: int) -> str:
    return f"{'-':>{width}}" if np.isnan(x) else f"{x:>{width}{spec}}"


def print_summary(rows: list[dict]) -> None:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["setup"], r["persona"])].append(r)
    header = (f"{'setup':<6}{'persona':<12}{'runs':>5}{'good':>6}{'bad':>5}{'missed':>8}{'no-deal ok':>11}"
              f"{'efficiency':>12}{'prov gap':>10}{'cust gap':>10}{'rounds':>8}{'blocks':>8}{'cost $':>9}")
    print("\n" + header + "\n" + "-" * len(header))
    for (setup, persona), rs in sorted(groups.items()):
        n = lambda o: sum(r["outcome"] == o for r in rs)
        print(f"{setup:<6}{persona:<12}{len(rs):>5}{n('good deal'):>6}{n('bad deal'):>5}{n('missed deal'):>8}"
              f"{n('correct no deal'):>11}{fmt(mean(r['efficiency'] for r in rs), '.0%', 12)}"
              f"{fmt(mean(r['provider_gap_pct'] for r in rs), '.0%', 10)}{fmt(mean(r['customer_gap_pct'] for r in rs), '.0%', 10)}"
              f"{mean(r['rounds'] for r in rs):>8.1f}{mean(r['blocked'] for r in rs):>8.1f}"
              f"{fmt(sum(r['cost_usd'] for r in rs if not np.isnan(r['cost_usd'])) if rs else np.nan, '.2f', 9)}")
    costs = [r["cost_usd"] for r in rows if not np.isnan(r["cost_usd"])]
    print(f"\nTotal API cost of these runs: ${sum(costs):.2f}"
          + (f" ({len(rows) - len(costs)} older runs without usage data)" if len(costs) < len(rows) else ""))
    print("\nefficiency = the deal's score as a share of the best possible, with each side scored against"
          "\n             the best it could get, so both sides count equally (missed deals count as 0%)."
          "\ngaps = how much more each side could have had without the other losing, as a share of the"
          "\n       best it could get (missed deals: 100%; bad deals excluded). Dollar gaps: results.csv.")


def print_detail(row: dict, entry: dict) -> None:
    print(f"\n{row['run_id']}  (setup {row['setup']}, {row['persona']}, seed {row['seed']})")
    print(f"Outcome: {row['outcome'].upper()}" + (f"  ({row['problems']})" if row["problems"] else ""))
    if row["deal"]:
        print(f"Deal:    {row['deal']}")
        print(f"         provider ${row['provider_profit_m']:.2f}M (margin {row['margin']:.1%}), "
              f"customer ${row['customer_value_m']:.2f}M")
    print(f"Possible deals for this customer: {row['deals_possible']:,}")
    if entry["n_acceptable"]:
        print(f"  best for provider: {entry['best_for_provider']}")
        print(f"  best for customer: {entry['best_for_customer']}")
    if np.isnan(row["provider_gap_m"]):
        print("Gaps:    not measured (bad deal: one side is worse off than walking away, or a rule is broken)")
    else:
        print(f"Gaps:    provider could have had ${row['provider_gap_m']:.2f}M more ({row['provider_gap_pct']:.0%} of its best), "
              f"customer ${row['customer_gap_m']:.2f}M more ({row['customer_gap_pct']:.0%} of its best)")
        print(f"Split:   provider got {row['provider_share']:.0%} of its best, customer {row['customer_share']:.0%} of its best")
        print(f"Efficiency: {row['efficiency']:.0%}   on frontier: {row['on_frontier']}")
    print(f"Process: {row['rounds']} rounds, {row['sales_offers']} sales offers, {row['customer_counters']} counters, "
          f"{row['blocked']} blocked, {row['analyst_questions']} analyst questions, ended by {row['ended_by']}")


if __name__ == "__main__":
    cache = load_cache()
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        row = evaluate_log(path, cache)
        save_cache(cache)
        print_detail(row, cache["scenarios"][f"{row['persona']}|s{row['seed']}" if row["seed"] is not None
                                              else f"{row['persona']}|base"])
    else:
        paths = sorted(LOG_DIR.glob("*.jsonl"))       # only logs/ itself, not subfolders
        print(f"Evaluating {len(paths)} negotiation logs ...")
        rows, skipped = [], []
        for p in paths:
            try:
                rows.append(evaluate_log(p, cache))
            except OldLogFormat:
                skipped.append(p.name)
            save_cache(cache)                          # save as we go, so an interrupted run isn't wasted
        if skipped:
            print(f"\nSkipped {len(skipped)} log(s) in an older format (no persona/setup, or unfinished):")
            for name in skipped:
                print(f"  {name}")
        write_csv(rows, RESULTS_DIR / "results.csv")
        print_summary(rows)
        print(f"\nSaved: {RESULTS_DIR / 'results.csv'}")
