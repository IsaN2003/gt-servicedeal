"""Evaluation: fake negotiation logs get the right outcome and gaps."""
import pytest

import evaluate as ev
from events import EventLog

DAY3_DEAL = dict(annual_fee_m=5.2, pricing_model="hybrid", escalation=0.025, length_years=10, availability=97.5,
                 penalty_cap=0.15, repairs=True, engines=True, rotables=False, lease_engine=True)


def fake_log(tmp_path, name, end, deal=None):
    log = EventLog(name, "midmerit", "A")
    log.add("negotiation_start", "system", 0, seed=None, scenario=None)
    log.add("offer", "sales", 1, message="", offer=DAY3_DEAL)
    if end == "deal":
        log.add("accept", "customer", 1, message="", offer=None)
        log.add("deal_closed", "system", 1, deal=deal)
    else:
        log.add("walk_away", "customer", 1, message="", offer=None)
        log.add("no_deal", "system", 1, rounds=1)
    path = tmp_path / f"{name}.jsonl"
    log.save(path)
    return path


@pytest.fixture(scope="module")
def cache():
    return {"fingerprint": "test", "scenarios": {}}


def test_good_deal(tmp_path, cache):
    row = ev.evaluate_log(fake_log(tmp_path, "good", "deal", DAY3_DEAL), cache)
    assert row["outcome"] == "good deal"
    assert row["provider_gap_m"] == pytest.approx(2.56, abs=0.01)
    assert row["customer_gap_m"] == pytest.approx(2.83, abs=0.01)
    assert row["provider_gap_pct"] == pytest.approx(0.26, abs=0.01)    # share of the provider's best ($9.72M)
    assert row["customer_gap_pct"] == pytest.approx(0.44, abs=0.01)    # share of the customer's best ($6.48M)
    assert row["provider_share"] == pytest.approx(0.54, abs=0.01)     # $5.23M of $9.72M
    assert row["customer_share"] == pytest.approx(0.31, abs=0.01)     # $2.04M of $6.48M
    assert row["efficiency"] == pytest.approx(0.62, abs=0.01)
    assert not row["on_frontier"]
    assert row["ended_by"] == "customer accept"


def test_bad_deal(tmp_path, cache):
    row = ev.evaluate_log(fake_log(tmp_path, "bad", "deal", dict(DAY3_DEAL, annual_fee_m=2.0)), cache)
    assert row["outcome"] == "bad deal"
    assert "provider loses money" in row["problems"]


def test_missed_deal(tmp_path, cache):
    row = ev.evaluate_log(fake_log(tmp_path, "missed", "walk"), cache)
    assert row["outcome"] == "missed deal"
    assert row["efficiency"] == 0.0
    assert row["provider_gap_pct"] == 1.0 and row["customer_gap_pct"] == 1.0


def test_old_log_format_is_rejected(tmp_path, cache):
    path = tmp_path / "old.jsonl"
    path.write_text('{"seq": 1, "type": "offer", "agent": "sales"}\n')
    with pytest.raises(ev.OldLogFormat):
        ev.evaluate_log(path, cache)
