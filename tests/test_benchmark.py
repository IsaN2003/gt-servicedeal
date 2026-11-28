"""Benchmark: the grid follows the offer rules, the fast scoring matches scoring.py,
and the frontier really is the set of best deals."""
import numpy as np
import pytest

import benchmark as bm
from offer import Offer
from scoring import provider_score, customer_score


@pytest.fixture(scope="module")
def mid_bench():
    """Benchmark for the base mid-merit persona (computed once for this file, ~10 s)."""
    from config import load_personas
    return bm.benchmark(load_personas()["personas"]["midmerit"])


def grid_offer(i) -> Offer:
    g = bm.GRID
    return Offer(annual_fee_m=round(g["fee"][i] / 1e6, 1), pricing_model=bm.MODELS[g["model"][i]],
                 escalation=g["escalation"][i], length_years=int(g["length"][i]), availability=g["availability"][i],
                 penalty_cap=g["penalty_cap"][i], repairs=bool(g["repairs"][i]), engines=bool(g["engines"][i]),
                 rotables=bool(g["rotables"][i]), lease_engine=bool(g["lease"][i]))


def test_grid_size_and_rules(mid_bench):
    g = bm.GRID
    assert len(g["fee"]) == 3_472_560
    assert not np.any((g["lease"] == 1) & (g["engines"] == 0))            # no lease engine without engines
    assert not np.any((g["availability"] > 96.0) & (g["engines"] == 0))   # no >96% without engines


def test_fast_scores_match_scoring_py(mid_bench, midmerit):
    rng = np.random.default_rng(1)
    sc = mid_bench["scores"]
    for i in rng.choice(len(bm.GRID["fee"]), 50, replace=False):
        offer = grid_offer(i)                      # also proves every grid deal is a valid Offer
        assert sc["profit"][i] == pytest.approx(provider_score(offer, midmerit)["profit"], abs=1)
        assert sc["value"][i] == pytest.approx(customer_score(offer, midmerit)["value"], abs=1)


def test_frontier_deals_are_not_dominated(mid_bench):
    sc, idx, front = mid_bench["scores"], mid_bench["acceptable_idx"], mid_bench["frontier_idx"]
    prof, val = sc["profit"][idx], sc["value"][idx]
    for i in front:
        better = (prof >= sc["profit"][i]) & (val >= sc["value"][i]) & ((prof > sc["profit"][i]) | (val > sc["value"][i]))
        assert not better.any()


def test_frontier_ends_are_the_best_for_each_side(mid_bench):
    sc, front = mid_bench["scores"], mid_bench["frontier_idx"]
    assert sc["profit"][front[0]] == pytest.approx(mid_bench["max_profit"])
    assert sc["value"][front[-1]] == pytest.approx(mid_bench["max_value"])


def test_gaps(mid_bench):
    sc, front = mid_bench["scores"], mid_bench["frontier_idx"]
    on = bm.gaps(mid_bench, sc["profit"][front[10]], sc["value"][front[10]])
    assert on["provider_gap"] == pytest.approx(0) and on["customer_gap"] == pytest.approx(0)
    none = bm.gaps(mid_bench, 0.0, 0.0)            # no deal: the gap is the best each side could have had
    assert none["provider_gap"] == pytest.approx(mid_bench["max_profit"])
    assert none["customer_gap"] == pytest.approx(mid_bench["max_value"])
