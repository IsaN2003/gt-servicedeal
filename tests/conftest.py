"""Shared setup for all tests: lets tests import from src/, and provides common helpers."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import load_personas   # noqa: E402  (must come after the path change)
from offer import Offer            # noqa: E402


@pytest.fixture
def personas():
    return load_personas()["personas"]


@pytest.fixture
def midmerit(personas):
    return personas["midmerit"]


def make_offer(**changes) -> Offer:
    """A valid full-scope offer (the scoring.py example); pass changes to vary one term."""
    terms = dict(annual_fee_m=5.5, pricing_model="hybrid", escalation=0.035, length_years=7,
                 availability=96.0, penalty_cap=0.10, repairs=True, engines=True, rotables=True,
                 lease_engine=False)
    terms.update(changes)
    return Offer(**terms)
