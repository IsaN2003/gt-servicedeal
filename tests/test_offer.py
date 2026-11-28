"""Offer validation: allowed values and the scope rules (design.md, section 1)."""
import pytest

from conftest import make_offer


def test_valid_offer_is_accepted():
    offer = make_offer()
    assert offer.full_scope()
    assert offer.scope_share() == pytest.approx(1.0)


@pytest.mark.parametrize("changes", [
    {"annual_fee_m": 4.85},          # not on a 0.1 step
    {"annual_fee_m": 12.5},          # above the maximum
    {"annual_fee_m": 1.0},           # below the minimum
    {"length_years": 8},             # not an allowed length
    {"escalation": 0.06},            # not an allowed escalation
    {"availability": 99.0},          # not an allowed availability
    {"penalty_cap": 0.5},            # not an allowed penalty cap
    {"pricing_model": "annual"},     # not a pricing model
])
def test_values_outside_the_allowed_lists_are_rejected(changes):
    with pytest.raises(ValueError):
        make_offer(**changes)


def test_empty_scope_is_rejected():
    with pytest.raises(ValueError, match="scope"):
        make_offer(repairs=False, engines=False, rotables=False)


def test_lease_engine_needs_engines_in_scope():
    with pytest.raises(ValueError, match="lease engine"):
        make_offer(engines=False, lease_engine=True)
    assert make_offer(lease_engine=True).lease_engine


def test_availability_above_96_needs_engines_in_scope():
    with pytest.raises(ValueError, match="96%"):
        make_offer(engines=False, availability=96.5)
    make_offer(engines=False, availability=96.0)      # 96% itself is fine without engines
    make_offer(engines=True, availability=97.5)       # and higher is fine with engines


def test_scope_share_matches_cost_shares():
    assert make_offer(repairs=False, rotables=False).scope_share() == pytest.approx(0.5)    # engines only
    assert make_offer(engines=False).scope_share() == pytest.approx(0.5)                     # repairs + rotables
