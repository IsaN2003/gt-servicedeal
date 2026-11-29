"""Exports negotiation logs for the deal room replay (visual/deal_room.html).

Usage:  python src/export_replay.py logs/A_midmerit_s5_<time>.jsonl [more logs ...]
        → writes visual/replays.js, which deal_room.html loads (just open the HTML in a browser)

For each log it saves:
  - the events, in order (who did what, where, with which message and terms)
  - every offer's scores for both sides, as a share of the best each side could get
  - this customer's Pareto frontier (same units), and the best balanced deal
  - the evaluation: outcome, efficiency and gaps

The data is written as a small JavaScript file (not JSON) so the page works when opened
straight from disk: browsers block loading JSON files from file:// pages.
"""
import json
import sys
from pathlib import Path

from offer import Offer
from scoring import provider_score, customer_score, check_risk_rules
from evaluate import read_log, rebuild_persona, load_cache, save_cache, scenario_benchmark, evaluate_log, OldLogFormat

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "visual" / "replays.js"
OFFER_EVENTS = ("offer", "counter", "blocked")
MAX_FRONTIER_POINTS = 150          # enough for a smooth curve, small enough for the page


def score_terms(terms: dict, persona: dict, max_p: float, max_v: float) -> dict:
    """Both sides' scores for a set of terms, in $M and as a share of each side's best."""
    try:
        offer = Offer(**terms)
    except ValueError:
        offer = Offer.model_construct(**terms)
    prov, cust = provider_score(offer, persona), customer_score(offer, persona)
    return {"summary": offer.summary(),
            "provider_m": round(prov["profit"] / 1e6, 2), "customer_m": round(cust["value"] / 1e6, 2),
            "margin": round(prov["margin"], 4),
            "provider_share": round(prov["profit"] / max_p, 4) if max_p else None,
            "customer_share": round(cust["value"] / max_v, 4) if max_v else None,
            "within_budget": bool(cust["within_budget"]),
            "rules_broken": check_risk_rules(offer, persona)}


def export_one(path: Path, cache: dict) -> dict:
    row = evaluate_log(path, cache)                     # outcome, efficiency, gaps (and fills the cache)
    events = read_log(path)
    start = next(e for e in events if e["type"] == "negotiation_start")
    persona = rebuild_persona(start, start["persona"])
    key = f"{start['persona']}|s{start.get('seed')}" if start.get("seed") is not None else f"{start['persona']}|base"
    entry = cache["scenarios"][key]

    fp, fv = entry.get("frontier_profit", []), entry.get("frontier_value", [])
    max_p, max_v = (max(fp), max(fv)) if fp else (0.0, 0.0)
    frontier = [{"p": round(p / max_p, 4), "c": round(v / max_v, 4)} for p, v in zip(fp, fv)]
    if len(frontier) > MAX_FRONTIER_POINTS:             # keep both ends, thin out the middle
        step = len(frontier) / MAX_FRONTIER_POINTS
        frontier = [frontier[int(i * step)] for i in range(MAX_FRONTIER_POINTS)] + [frontier[-1]]
    best = max(frontier, key=lambda pt: pt["p"] + pt["c"]) if frontier else None

    out_events = []
    for e in events:
        item = {k: e.get(k) for k in ("seq", "round", "agent", "type", "location")}
        for k in ("message", "question", "rules_broken", "blocked_action"):
            if e.get(k) is not None:
                item[k] = e[k]
        terms = e.get("offer") or e.get("deal") or (e.get("terms") if e["type"] == "ask_analyst" else None)
        if terms:
            item["terms"] = score_terms(terms, persona, max_p, max_v)
        out_events.append(item)

    clean = lambda x: None if isinstance(x, float) and x != x else x      # NaN → null for JavaScript
    return {
        "run_id": start["run_id"], "setup": start["setup"], "persona": start["persona"], "seed": start.get("seed"),
        "persona_name": persona["name"], "description": start.get("description", ""), "model": start.get("model"),
        "max_rounds": start.get("max_rounds", 12),
        "scenario": {k: persona[k] for k in ("hours_per_year", "starts_per_year", "downtime_cost_per_hour")},
        "best_provider_m": round(max_p / 1e6, 2), "best_customer_m": round(max_v / 1e6, 2),
        "frontier": frontier, "best_balanced": best,
        "best_for_provider": entry.get("best_for_provider"), "best_for_customer": entry.get("best_for_customer"),
        "result": {k: clean(row[k]) for k in ("outcome", "problems", "deal", "efficiency", "provider_gap_pct",
                                               "customer_gap_pct", "provider_share", "customer_share", "rounds")},
        "events": out_events,
    }


if __name__ == "__main__":
    paths = [Path(a) for a in sys.argv[1:]]
    if not paths:
        sys.exit("Give one or more logs, e.g. python src/export_replay.py logs/A_midmerit_s5_<time>.jsonl")
    cache = load_cache()
    replays = []
    for p in paths:
        try:
            replays.append(export_one(p, cache))
            print(f"  exported {p.name}")
        except OldLogFormat:
            print(f"  skipped {p.name} (older log format)")
    save_cache(cache)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("// Generated by src/export_replay.py: negotiation replays for deal_room.html\n"
                   f"window.REPLAYS = {json.dumps(replays, indent=1)};\n", encoding="utf-8")
    print(f"Saved {len(replays)} replay(s) to {OUT.relative_to(ROOT)}. Open visual/deal_room.html in a browser.")
