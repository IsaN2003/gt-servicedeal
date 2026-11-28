"""The benchmark (design.md, section 7): every possible deal, scored for both sides.

For one scenario, this scores all ~3.5 million valid combinations of allowed contract terms
at once (with NumPy), keeps the deals acceptable to both sides, and finds the
Pareto frontier: the deals where neither side can gain without the other losing.
An agreed deal is then compared with the best deals that were possible.

The formulas are the same as scoring.py, written for many deals at once.
A self-test checks the two give identical answers.
"""
import itertools
import time

import numpy as np

from config import load_settings, load_personas
from scoring import persona_economics

S = load_settings()
T = S["terms"]
MODELS = T["pricing_model"]                     # ["fixed", "hybrid", "per_hour"]
SCOPES = [(r, e, ro) for r in (0, 1) for e in (0, 1) for ro in (0, 1) if r or e or ro]


def deal_grid() -> dict:
    """Every allowed combination of the 8 terms, as flat NumPy arrays."""
    fee = T["annual_fee_m"]
    fees = np.round(np.arange(fee["min"], fee["max"] + 1e-9, fee["step"]), 1)
    # scope + lease engine combinations (a lease engine needs engines in scope)
    scope_lease = [(r, e, ro, le) for (r, e, ro) in SCOPES for le in (0, 1) if not (le and not e)]
    combos = itertools.product(range(len(fees)), range(len(MODELS)), T["escalation"], T["length_years"],
                               T["availability"], T["penalty_cap"], range(len(scope_lease)))
    arr = np.array(list(combos), dtype=float)
    sl = np.array(scope_lease, dtype=float)[arr[:, 6].astype(int)]
    # an availability guarantee above 96% needs engines in scope (same rule as offer.py)
    keep = ~((arr[:, 4] > 96.0 + 1e-9) & (sl[:, 1] == 0))
    arr, sl = arr[keep], sl[keep]
    return {
        "fee": fees[arr[:, 0].astype(int)] * 1e6,
        "model": arr[:, 1].astype(int),
        "escalation": arr[:, 2],
        "length": arr[:, 3].astype(int),
        "availability": arr[:, 4],
        "penalty_cap": arr[:, 5],
        "repairs": sl[:, 0], "engines": sl[:, 1], "rotables": sl[:, 2], "lease": sl[:, 3],
    }


GRID = None   # built once, then reused for every scenario


def score_all(p: dict) -> dict:
    """Provider and customer scores, and acceptability, for every deal in the grid."""
    global GRID
    if GRID is None:
        GRID = deal_grid()
    g = GRID
    econ = persona_economics(p)
    C, H, D, U = econ["full_cost"], p["hours_per_year"], p["downtime_cost_per_hour"], p["usage_uncertainty"]

    shares = S["scope_cost_share"]
    s = shares["repairs"] * g["repairs"] + shares["engines"] * g["engines"] + shares["rotables"] * g["rotables"]
    fee_var = np.array([S["fee_variable_share"][m] for m in MODELS])[g["model"]]
    mismatch = np.abs(econ["variable_cost_share"] - fee_var)
    miss = np.vectorize(lambda a: S["miss_probability"][a])(g["availability"])
    eff_avail = np.minimum(g["availability"] + S["lease_engine_availability_bonus"] * g["lease"],
                           S["max_effective_availability"]) / 100
    walk_down = (1 - S["walkaway"]["availability"] / 100) * H * D

    profit = np.zeros_like(g["fee"]); revenue = np.zeros_like(g["fee"]); value = np.zeros_like(g["fee"])
    for t in range(1, max(T["length_years"]) + 1):
        active = g["length"] >= t                                  # only years inside the contract
        disc = 1 / (1 + S["discount_rate"]) ** (t - 1)
        growth = (1 + S["cost_inflation"]) ** (t - 1)
        rev = g["fee"] * (1 + g["escalation"]) ** (t - 1)
        service = C * s * growth
        avail_cost = service * S["availability_cost_per_point"] * (g["availability"] - 95)
        lease_cost = S["lease_engine_cost_share"] * C * growth * g["lease"]
        penalty = miss * g["penalty_cap"] * rev
        p_risk = S["risk_weight"] * U * rev * mismatch
        yearly_profit = rev - service - avail_cost - lease_cost - penalty - p_risk

        uncovered = S["uncovered_cost_multiplier"] * C * (1 - s) * growth
        downtime = (1 - eff_avail) * H * D
        c_risk = S["risk_weight"] * U * rev * fee_var
        deal_cost = rev + uncovered + downtime - penalty + c_risk
        walk_cost = S["walkaway"]["cost_share"] * C * growth + walk_down

        profit += np.where(active, yearly_profit * disc, 0)
        revenue += np.where(active, rev * disc, 0)
        value += np.where(active, (walk_cost - deal_cost) * disc, 0)

    r = S["risk_rules"]
    margin = profit / revenue
    rules_ok = ((g["penalty_cap"] <= r["max_penalty_cap"] + 1e-9)
                & (margin >= r["min_margin"])
                & ~((g["length"] >= r["long_contract_years"]) & (g["escalation"] < r["min_escalation_long"] - 1e-9))
                & ~((g["availability"] >= r["top_availability"]) & ~((g["repairs"] == 1) & (g["engines"] == 1) & (g["rotables"] == 1))))
    within_budget = g["fee"] <= econ["max_budget"]
    acceptable = (profit > 0) & (value > 0) & rules_ok & within_budget
    return {"profit": profit, "value": value, "margin": margin, "acceptable": acceptable}


def pareto_frontier(profit: np.ndarray, value: np.ndarray) -> np.ndarray:
    """Indices of deals where neither side can gain without the other losing."""
    order = np.lexsort((-value, -profit))          # highest profit first (ties: highest value first)
    frontier, best_value = [], -np.inf
    for i in order:
        if value[i] > best_value:
            frontier.append(i)
            best_value = value[i]
    return np.array(frontier, dtype=int)


def benchmark(p: dict) -> dict:
    """Scores every deal for a scenario and finds the Pareto frontier of acceptable deals."""
    sc = score_all(p)
    idx = np.flatnonzero(sc["acceptable"])
    result = {"scores": sc, "acceptable_idx": idx, "n_acceptable": len(idx)}
    if len(idx):
        front = idx[pareto_frontier(sc["profit"][idx], sc["value"][idx])]
        result.update({"frontier_idx": front,
                       "max_profit": sc["profit"][idx].max(), "max_value": sc["value"][idx].max()})
    return result


def gaps(bench: dict, deal_profit: float, deal_value: float) -> dict:
    """How much more each side could have had, without the other side losing."""
    if bench["n_acceptable"] == 0:
        return {"provider_gap": 0.0, "customer_gap": 0.0}
    sc, idx = bench["scores"], bench["acceptable_idx"]
    prof, val = sc["profit"][idx], sc["value"][idx]
    best_p = prof[val >= deal_value].max(initial=deal_profit)   # customer no worse off
    best_c = val[prof >= deal_profit].max(initial=deal_value)   # provider no worse off
    return {"provider_gap": max(best_p - deal_profit, 0.0), "customer_gap": max(best_c - deal_value, 0.0)}


def describe(i: int) -> str:
    g = GRID
    scope = "+".join(n for n in ("repairs", "engines", "rotables") if g[n][i])
    return (f"${g['fee'][i]/1e6:.1f}M/yr, {MODELS[g['model'][i]]}, {g['escalation'][i]:.1%} escalation, "
            f"{g['length'][i]} yrs, {g['availability'][i]:.1f}% availability, {g['penalty_cap'][i]:.0%} penalty cap, "
            f"scope: {scope}, lease engine: {'yes' if g['lease'][i] else 'no'}")


if __name__ == "__main__":
    from offer import Offer
    from scoring import provider_score, customer_score, check_risk_rules

    p = load_personas()["personas"]["midmerit"]
    start = time.time()
    b = benchmark(p)
    print(f"Scored {len(GRID['fee']):,} possible deals in {time.time() - start:.1f}s")
    print(f"Acceptable to both sides: {b['n_acceptable']:,}")
    print(f"Pareto frontier: {len(b['frontier_idx'])} deals\n")

    sc = b["scores"]
    front = b["frontier_idx"]
    for label, i in [("Best for the provider", front[0]), ("Middle of the frontier", front[len(front) // 2]),
                     ("Best for the customer", front[-1])]:
        print(f"{label}: {describe(i)}")
        print(f"   provider ${sc['profit'][i]/1e6:.2f}M, customer ${sc['value'][i]/1e6:.2f}M")

    # Check against scoring.py on random deals: must match exactly
    rng = np.random.default_rng(0)
    worst = 0.0
    for i in rng.choice(len(GRID["fee"]), 300, replace=False):
        g = GRID
        o = Offer(annual_fee_m=round(g["fee"][i] / 1e6, 1), pricing_model=MODELS[g["model"][i]],
                  escalation=g["escalation"][i], length_years=int(g["length"][i]), availability=g["availability"][i],
                  penalty_cap=g["penalty_cap"][i], repairs=bool(g["repairs"][i]), engines=bool(g["engines"][i]),
                  rotables=bool(g["rotables"][i]), lease_engine=bool(g["lease"][i]))
        pr, cu = provider_score(o, p), customer_score(o, p)
        ok = pr["profit"] > 0 and cu["value"] > 0 and cu["within_budget"] and not check_risk_rules(o, p)
        assert ok == bool(sc["acceptable"][i]), f"acceptability differs for deal {i}"
        worst = max(worst, abs(pr["profit"] - sc["profit"][i]), abs(cu["value"] - sc["value"][i]))
    print(f"\nChecked 300 random deals against scoring.py: largest difference ${worst:.6f} (should be ~0)")

    # The Day 3 mid-merit deal, compared with the benchmark
    deal = Offer(annual_fee_m=5.2, pricing_model="hybrid", escalation=0.025, length_years=10, availability=97.5,
                 penalty_cap=0.15, repairs=True, engines=True, rotables=False, lease_engine=True)
    dp, dv = provider_score(deal, p)["profit"], customer_score(deal, p)["value"]
    gp = gaps(b, dp, dv)
    print(f"\nDay 3 mid-merit deal: provider ${dp/1e6:.2f}M, customer ${dv/1e6:.2f}M")
    print(f"   provider could have had ${gp['provider_gap']/1e6:.2f}M more; customer ${gp['customer_gap']/1e6:.2f}M more")
