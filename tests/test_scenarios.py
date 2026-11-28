"""Scenario variation: same seed = same customer; values stay within ±10%."""
import pytest

from scenarios import make_scenario, VARIED_FIELDS


def test_same_seed_gives_same_scenario():
    assert make_scenario("midmerit", 7) == make_scenario("midmerit", 7)


def test_different_seeds_give_different_scenarios():
    assert make_scenario("midmerit", 1) != make_scenario("midmerit", 2)


@pytest.mark.parametrize("persona_key", ["industrial", "midmerit", "peaking", "datacentre"])
def test_variation_stays_within_10_percent(personas, persona_key):
    base = personas[persona_key]
    for seed in range(1, 31):
        s = make_scenario(persona_key, seed)
        for field in VARIED_FIELDS:
            assert abs(s[field] / base[field] - 1) <= 0.10 + 0.01, (field, seed)   # +0.01 allows for rounding
        assert s["starts_per_year"] == base["starts_per_year"]                     # not varied
