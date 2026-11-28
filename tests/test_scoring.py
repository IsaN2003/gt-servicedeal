"""Scoring: known values from the scoring.py self-test, plus sanity checks that
the scores move in the right direction when one term changes."""
import pytest

from conftest import make_offer
from scoring import provider_score, customer_score, check_risk_rules, persona_economics


# ---------- Known values (the worked examples in scoring.py) ----------

def test_known_example_a(midmerit):
    offer = make_offer(annual_fee_m=5.5)
    assert provider_score(offer, midmerit)["profit"] / 1e6 == pytest.approx(3.70, abs=0.01)
    assert provider_score(offer, midmerit)["margin"] == pytest.approx(0.109, abs=0.001)
    assert customer_score(offer, midmerit)["value"] / 1e6 == pytest.approx(0.12, abs=0.01)
    assert check_risk_rules(offer, midmerit) == []


def test_known_example_b_breaks_minimum_margin(midmerit):
    offer = make_offer(annual_fee_m=5.2)
    broken = check_risk_rules(offer, midmerit)
    assert len(broken) == 1 and broken[0].startswith("R2")


# ---------- Sanity: one change, the expected direction ----------

def test_higher_fee_helps_provider_and_costs_customer(midmerit):
    low, high = make_offer(annual_fee_m=5.0), make_offer(annual_fee_m=6.0)
    assert provider_score(high, midmerit)["profit"] > provider_score(low, midmerit)["profit"]
    assert customer_score(high, midmerit)["value"] < customer_score(low, midmerit)["value"]


def test_higher_availability_costs_provider(midmerit):
    a95, a97 = make_offer(availability=95.0), make_offer(availability=97.0)
    assert provider_score(a97, midmerit)["profit"] < provider_score(a95, midmerit)["profit"]


def test_lease_engine_costs_provider_and_helps_customer(midmerit):
    no, yes = make_offer(), make_offer(lease_engine=True)
    assert provider_score(yes, midmerit)["profit"] < provider_score(no, midmerit)["profit"]
    assert customer_score(yes, midmerit)["value"] > customer_score(no, midmerit)["value"]


def test_downtime_cost_raises_value_of_availability(midmerit):
    """A customer losing more per hour of downtime gains more from a better guarantee."""
    expensive = dict(midmerit, downtime_cost_per_hour=midmerit["downtime_cost_per_hour"] * 3)
    gain = lambda p: customer_score(make_offer(availability=97.0), p)["value"] - customer_score(make_offer(availability=95.0), p)["value"]
    assert gain(expensive) > gain(midmerit)


def test_starts_add_to_maintenance_cost(midmerit):
    more_starts = dict(midmerit, starts_per_year=midmerit["starts_per_year"] * 2)
    assert persona_economics(more_starts)["full_cost"] > persona_economics(midmerit)["full_cost"]


# ---------- Risk rules ----------

def test_rule_r1_penalty_cap(midmerit):
    assert any(r.startswith("R1") for r in check_risk_rules(make_offer(penalty_cap=0.25, annual_fee_m=7.0), midmerit))


def test_rule_r3_long_contract_needs_escalation(midmerit):
    offer = make_offer(length_years=10, escalation=0.02, annual_fee_m=7.0)
    assert any(r.startswith("R3") for r in check_risk_rules(offer, midmerit))


def test_rule_r4_top_availability_needs_full_scope(midmerit):
    offer = make_offer(availability=98.0, rotables=False, annual_fee_m=7.0)
    assert any(r.startswith("R4") for r in check_risk_rules(offer, midmerit))
