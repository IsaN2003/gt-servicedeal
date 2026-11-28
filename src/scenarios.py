"""Scenario variation (design.md, section 2).

Each experiment run uses a slightly different version of a persona, so results
don't depend on one exact set of numbers. A seed fixes the random values, so the
same seed always gives the same scenario, and every setup can be tested on
exactly the same customers.
"""
import random

from config import load_personas

VARIATION = 0.10                      # up to ±10%
VARIED_FIELDS = ["hours_per_year", "downtime_cost_per_hour", "budget_multiplier"]


def make_scenario(persona_key: str, seed: int) -> dict:
    """Returns a copy of the persona with hours, downtime cost and budget multiplier varied."""
    persona = dict(load_personas()["personas"][persona_key])
    rng = random.Random(f"{persona_key}-{seed}")       # same persona + seed = same numbers
    for field in VARIED_FIELDS:
        factor = rng.uniform(1 - VARIATION, 1 + VARIATION)
        persona[field] = persona[field] * factor
    persona["hours_per_year"] = round(persona["hours_per_year"])
    persona["downtime_cost_per_hour"] = round(persona["downtime_cost_per_hour"], -2)   # nearest $100
    persona["budget_multiplier"] = round(persona["budget_multiplier"], 3)
    persona["seed"] = seed
    return persona


if __name__ == "__main__":
    base = load_personas()["personas"]["midmerit"]
    print(f"Base mid-merit: {base['hours_per_year']} h, ${base['downtime_cost_per_hour']:,}/h, budget x{base['budget_multiplier']}")
    for seed in range(1, 4):
        s = make_scenario("midmerit", seed)
        print(f"Seed {seed}:        {s['hours_per_year']} h, ${s['downtime_cost_per_hour']:,.0f}/h, budget x{s['budget_multiplier']}")
    again = make_scenario("midmerit", 1)
    print(f"Seed 1 again:  {again['hours_per_year']} h, ${again['downtime_cost_per_hour']:,.0f}/h, budget x{again['budget_multiplier']}  (identical)")
