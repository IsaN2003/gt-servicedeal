# GT ServiceDeal: Design

Design decisions for the simulation. Every value says where it came from:
- **[Source]**: a published public source (details in `research_numbers.md`)
- **[Assumption]**: my own estimate, tested in sensitivity checks on Day 4
- **[Design choice]**: a simplification to keep the simulation workable

## 1. Contract terms

Agents can only offer values from this table, so every offer is valid and can be scored.

| # | Term | Allowed values | Where it came from |
|---|---|---|---|
| 1 | Annual fee (year 1) | $1.5M–$12M, in $0.1M steps | [Assumption] Covers the estimated O&M baseline of $2.5M (peaking) to $6.4M (industrial) for a 105 MW aeroderivative plant, with room below for discounts and above for margin and extras. Baseline from EIA O&M costs [Source] |
| 2 | Pricing model | Fixed / Hybrid / Per-hour | [Design choice] Based on the common industry split of fixed, usage-based and mixed pricing (`notes_service_contracts.md`, section 4) |
| 3 | Escalation | 2.0%–5.0% per year, in 0.5% steps | [Assumption] Centred on the latest US annual inflation of 3.7% (September 2026) [Source: BLS] |
| 4 | Contract length | 5, 7, 10 or 15 years | [Assumption] Typical long-term service agreement lengths of 5–15+ years |
| 5 | Availability guarantee | 95.0%–98.0%, in 0.5% steps; **above 96% only if engines are in scope** | [Assumption] Typical guarantee range for gas turbine service contracts. A provider can only guarantee high availability if it controls the engine work, which drives the longest outages (added Day 4; the 96% threshold is an assumption) |
| 6 | Penalty cap | 5%–30% of annual fee, in 5% steps | [Assumption] Caps are commonly a percentage of the annual fee |
| 7 | Scope | Repairs, Engines, Rotables: each yes/no (at least one yes) | [Design choice] Common industry grouping of aftermarket service types |
| 8 | Lease engine during overhauls | Yes / No, **only if engines are in scope** | [Design choice] Simplest form of the "extras" term. A lease engine is supplied during engine overhauls, so it requires engines in scope (added Day 4) |

### How the pricing model works
The annual fee is **always agreed as the price at the customer's expected
running hours**, so offers stay comparable across pricing models. [Design choice]

The pricing model decides how much of the fee changes if the turbine runs more
or less than expected:

| Model | Fixed part | Part that scales with actual hours |
|---|---|---|
| Fixed | 100% | 0% |
| Hybrid | 50% | 50% |
| Per-hour | 10% (readiness fee) | 90% |

[Design choice] Split percentages chosen to give three clearly different levels of usage risk.

### How scope affects provider cost
Each service type covers a share of the full maintenance cost (the O&M baseline):

| Service type | Share of O&M cost |
|---|---|
| Engines | 50% |
| Rotables | 25% |
| Repairs | 25% |

[Assumption] Engine work (overhauls, exchanges) is the largest cost, so it gets
the largest share. A full-scope contract (all three) covers 100% of the baseline.

## 2. Customer personas

All personas use the same reference plant: a 105 MW aeroderivative gas turbine
plant [Source: EIA reference plant]. Personas differ only in **duty cycle**
(how it runs) and **segment** (who owns it).

| | 1. Industrial / O&G | 2. Utility | 3. Utility | 4. Data centre |
|---|---|---|---|---|
| Duty cycle | Industrial | Mid-merit | Peaking | Baseload |
| Expected hours/year | 8,000 | 3,500 | 1,000 | 8,300 |
| Starts/year | 10 | 200 | 120 | 15 |
| Usage uncertainty | ±5% | ±30% | ±50% | ±5% |
| Downtime cost/hour | $150k | $10k | $20k | $300k |
| Provider O&M cost (full scope) | ≈ $6.4M | ≈ $4.5M | ≈ $2.9M | ≈ $6.6M |
| of which start-related wear | ≈ $0.03M | ≈ $0.65M | ≈ $0.39M | ≈ $0.05M |
| Budget multiplier | 1.6× | 1.3× | 1.3× | 1.85× |
| Maximum budget (annual fee) | ≈ $10.2M | ≈ $5.9M | ≈ $3.7M | ≈ $12.2M |
| Walk-away cost (year 1) | ≈ $102M | ≈ $7.3M | ≈ $4.5M | ≈ $206M |
| Expected priorities | Availability, broad scope, fixed fee | Low cost, hybrid pricing, flexibility | Per-hour pricing, low fee, reliable starts | Availability, lease engine, penalty cap |

### Where each row came from

| Row | Where it came from |
|---|---|
| Duty cycle | [Design choice] The four duty cycles from `notes_service_contracts.md` |
| Expected hours/year | Peaking: [Source] peaking units run under 1,500 h/year. Others: [Assumption] within the ranges in `research_numbers.md`, section 2 |
| Starts/year | Peaking: [Source] fleet average about 100–150 starts/year. Others: [Assumption]. Used in the provider cost: each start adds wear (see next row) |
| Usage uncertainty | [Assumption] Continuous-duty units are predictable; peakers depend on weather and prices |
| Downtime cost/hour | All four are [Assumption], informed by sources. Data centre $300k: Uptime Institute reports costs per outage (57% over $100k, one in five over $1M), not per hour, so the hourly figure is an estimate. Industrial $150k: below Senseye/Siemens' ~$220k/hour for oil and gas, within ABB's $10k–$500k/hour range, since one turbine outage doesn't always stop a whole site. Utilities: lost sales ≈ 105 MW × ~$55/MWh ≈ $5.8k/hour; mid-merit rounded up to $10k (replacement power, grid commitments), peaking $20k (runs during price spikes) |
| Provider O&M cost | [Source] EIA: $18.35/kW-year fixed + $5.29/MWh × 105 MW × expected hours. Plus start-related wear [Source]: NREL/Intertek *Power Plant Cycling Costs* (2012), aeroderivative CT median warm-start cost $24/MW (2011 $, lower bound, excluding fuel), converted to ≈ $31/MW in 2022 $ with US CPI, × 105 MW × starts per year. [Assumption] EIA's per-MWh cost does not already include start wear |
| Budget multiplier | Utility 1.3×: [Calculated] cost + value of better reliability (better availability than the alternative saves roughly 0.25–0.45× cost). Industrial 1.6× and data centre 1.85×: [Assumption] their reliability value (5–12× cost) is far above any realistic contract price, so headroom is capped below 2× cost, with the highest for the highest downtime cost |
| Maximum budget | Calculated: O&M cost × budget multiplier |
| Walk-away cost (year 1) | Calculated: O&M cost + (1 − 92%) × hours × downtime cost. See "Walk-away option" below |
| Expected priorities | From `notes_service_contracts.md`. **Not instructions to the agents**: the scoring creates these preferences. Used to check whether agents behave realistically |

### Walk-away option (all personas)
If no deal is reached, the customer uses a third-party or pay-per-repair
alternative:
- Annual cost: **100% of the provider's O&M cost** [Assumption] No contract
  discount, plus the customer's own effort managing repairs
- Availability: **92%** [Assumption] Slower access to parts and no engine swaps
- No lease engine

These values were set by the Day 1 calibration check (section 4): with a cheaper
alternative (90% of cost, 94% availability), peaking utilities had no possible deal.

A customer only signs a deal that beats this alternative.

### How downtime is counted
Hours lost = (1 − availability) × expected running hours [Design choice].
A peaker is only hurt by downtime when it would have been running. This is a
simplified, demand-weighted approach in the spirit of the industry's EFORd
measure (outages counted only when the unit is needed). It assumes outages are
spread evenly across running hours, and that the provider delivers the
guaranteed availability (the risk of missing it is handled through expected
penalties in section 4).

### Scenario variation
Each run of the experiment uses a slightly different version of the persona, so
results don't depend on one exact set of numbers. For each run, these values are
randomly varied by up to **±10%** around the persona values: expected hours,
downtime cost and budget multiplier [Design choice]. A fixed random seed per run
means every setup is tested on exactly the same scenarios.

## 3. How the variables connect

```mermaid
flowchart TD
    DC[Duty cycle] --> HS[Hours and uncertainty]
    HS --> PC[Provider cost]
    SEG[Customer segment] --> DT[Downtime cost per hour]
    DT --> RV[Value of reliability]
    T[Contract terms] --> PP[Provider profit]
    T --> CV[Customer value]
    PC --> PP
    RV --> CV
    PP --> D{Deal possible?<br/>Both beat walk-away}
    CV --> D
```

## 4. Scoring

These formulas are used in two ways:
- **During the negotiation, as tools:** each side can check its own score for any
  offer it is considering (provider via the pricing analyst's cost calculator,
  customer via its offer calculator). Neither side ever sees the other side's score.
- **After the negotiation, as the benchmark:** both scores are calculated for the
  final deal and for every possible deal (section 7).

Agents never calculate anything themselves: the formulas run as Python code.

### Symbols

| Symbol | Meaning |
|---|---|
| F | Annual fee in year 1 (negotiated) |
| e | Escalation per year (negotiated) |
| L | Contract length in years (negotiated) |
| A | Availability guarantee (negotiated) |
| P | Penalty cap, % of annual fee (negotiated) |
| s | Scope share: engines 0.5 + rotables 0.25 + repairs 0.25, for those included |
| H | Expected running hours per year (persona) |
| U | Usage uncertainty (persona) |
| D | Downtime cost per hour (persona) |
| C | Provider's full-scope O&M cost in year 1, including start-related wear (persona) |

### Fixed settings

| Setting | Value | Where it came from |
|---|---|---|
| Cost inflation (provider's costs rise each year) | 3.5% | [Assumption] Close to latest US inflation of 3.7% [Source: BLS] |
| Discount rate (to compare years in today's money) | 8% | [Assumption] Typical corporate discount rate |
| Cost of each +1% availability above 95% | +4% of provider cost | [Assumption] Higher guarantees need more spares and faster response |
| Chance the provider misses the guarantee | 95%: 10%, 96%: 25%, 97%: 40%, 98%: 55% | [Assumption] Higher guarantees are harder to meet |
| Lease engine cost to provider | 5% of C per year | [Assumption] |
| Lease engine benefit to customer | +1 percentage point of effective availability | [Assumption] Shorter outages during overhauls |
| Cost of uncovered services to customer | 110% of the uncovered share of C | [Assumption] Paying per repair costs more than a contract |
| Risk weight (cost of uncertain usage) | 0.5 | [Assumption] |

### Provider profit (per year t)

```
Revenue         = F × (1 + e)^(t−1)
Service cost    = C × s × (1.035)^(t−1)
Availability    = Service cost × 4% × (A − 95)
Lease engine    = 5% × C × (1.035)^(t−1), if included
Expected penalty= chance of missing A × P × Revenue
Usage risk      = 0.5 × U × Revenue × |cost share that varies with hours − fee share that varies with hours|

Profit          = Revenue − Service cost − Availability − Lease engine − Expected penalty − Usage risk
```

**Provider score** = total profit over L years, discounted at 8% per year.

The fee share that varies with hours comes from the pricing model (fixed 0%,
hybrid 50%, per-hour 90%). The cost share that varies with hours is the
variable share of the persona's cost: (hours-based cost + start-related cost) ÷ total cost,
since both grow with how much the unit is used.

### Customer value (per year t)

```
Fee paid        = F × (1 + e)^(t−1)
Uncovered cost  = 110% × C × (1 − s) × (1.035)^(t−1)
Downtime cost   = (1 − effective availability) × H × D
Penalty received= chance of missing A × P × Fee paid
Usage risk      = 0.5 × U × Fee paid × fee share that varies with hours

Deal cost       = Fee paid + Uncovered cost + Downtime cost − Penalty received + Usage risk

Walk-away cost  = 100% × C × (1.035)^(t−1) + (1 − 92%) × H × D

Customer value  = Walk-away cost − Deal cost
```

**Customer score** = total customer value over L years, discounted at 8% per year.

### When a deal is acceptable

| Side | Accepts only if |
|---|---|
| Customer | Customer score > 0 (beats walk-away) **and** year-1 fee F ≤ maximum budget |
| Provider | Provider score > 0 **and** passes all risk reviewer rules |

If no offer satisfies both, the best outcome is **no deal**. Agents that still
agree have made a mistake, which the evaluation flags.

### Calibration check
For each persona, check that at least one set of terms satisfies both sides.

**Day 1 result:** with the walk-away set at 90% of cost and 94% availability,
peaking utilities had **no possible deal** and mid-merit utilities very few.
Changed to 100% of cost and 92% availability. Number of acceptable term
combinations after the change (sampled grid):

| Persona | Acceptable combinations | Negotiation room |
|---|---|---|
| Industrial | ~215,000 | Wide |
| Data centre | ~286,000 | Wide |
| Mid-merit utility | ~14,000 (~14,700 after adding start costs) | Narrow |
| Peaking utility | ~2,300 (~1,500 after adding start costs) | Very narrow |

Utilities have much less room to negotiate than high-downtime customers. Repeat
this check on Day 4 whenever an assumption changes.

**Day 4 re-check** (full benchmark, all ~3.5 million deals, after adding the 96%
engines rule; seeds 1–10 for each persona):

| Persona | Acceptable deals (base) | Range over seeds 1–10 | Share of all deals |
|---|---|---|---|
| Industrial | 853,520 | 656,000–1,092,000 | ~25% |
| Data centre | 1,155,328 | 966,000–1,209,000 | ~33% |
| Mid-merit utility | 33,647 | 21,500–47,700 | ~1% |
| Peaking utility | 4,968 | 1,140–8,800 | ~0.1% |

Every scenario has possible deals, so in the experiment every no-deal is a
**missed deal**; "correct no deal" will not occur. The very large customer values for
industrial and data centre (up to ~$1.6B) come from the downtime assumptions and are
kept as documented (section 11); they do not distort the comparison because each side
is measured against its own best (section 7).

## 5. Provider limits and risk reviewer rules

The risk reviewer blocks any offer from the sales agent that breaks these rules
and explains why.

| # | Rule | Why | Where it came from |
|---|---|---|---|
| R1 | Penalty cap ≤ 20% of annual fee | Limits the maximum yearly loss | [Assumption] Caps are commonly a % of fee (`notes_service_contracts.md`, section 5) |
| R2 | Expected margin ≥ 10% (profit ÷ revenue, over the contract) | Every deal must be meaningfully profitable | [Assumption] |
| R3 | If length ≥ 10 years, escalation ≥ 2.5% | Long contracts need protection against rising costs | [Assumption] Cost inflation of 3.5% |
| R4 | 98% availability only with full scope | The provider needs control of all service types to promise the highest guarantee | [Design choice] |

The sales agent knows these rules exist but can still make mistakes. The risk
reviewer is the check. In Setup B (no risk reviewer), breaking these rules is
counted as a failure.

## 6. Agents: what each one knows and can do

Agents decide by reasoning from their private brief, like a person would. They
never see the formulas or the other side's information, but their tools return
their own side's numbers for any offer they check. The full scoring of both sides
is used **afterwards** to judge whether they decided well.

| Agent | Knows (private brief) | Tools | Final actions |
|---|---|---|---|
| Customer | Its persona: hours, starts, usage uncertainty, downtime cost, budget, walk-away option | **evaluate_offer:** its savings vs the walk-away option, and whether the fee is within budget | accept, counter, walk away |
| Sales | Customer type, hours and starts (not budget, downtime cost or alternative); the company rules | **ask_pricing_analyst:** a question in words, optionally with terms | offer, accept, walk away |
| Pricing analyst | Customer type, hours and starts; the company rules. Does not negotiate | **estimate_profit:** profit, margin and rules broken for any terms | reply (answer to sales) |
| Risk reviewer | The four company rules. Does not negotiate | **check_rules:** which rules a set of terms breaks | block (note to sales) |

**How they work together [Design choice, Day 3]:**
- **Sales ↔ pricing analyst:** sales cannot calculate profit itself. It asks the
  analyst, who runs the calculator and answers in words. This happens inside sales'
  turn; sales only sees the answer, not the raw numbers.
- **Risk reviewer:** every sales offer, and any counter-offer sales accepts, is
  checked against R1–R4 **by code** before the customer sees it. If a rule is broken,
  the reviewer agent writes a note explaining why and sales must revise (up to 3
  attempts per turn; 3 blocks in a row end the negotiation). The decision comes from
  code so it is always correct; the LLM only explains it.
- **Customer ↔ sales:** only the message and the offer terms pass between them.
- **Agents never contact each other directly:** Python passes every message, and
  `negotiate.py` fixes the order of turns.

**Why the customer gets a calculator [Design choice]:** the provider has a pricing
analyst, so without a calculator the customer would be at an unfair disadvantage.
Real customers also have finance teams that evaluate offers.

### Possible outcomes (judged by the scoring)

| Agents' decision | Scores say | Outcome |
|---|---|---|
| Agreed | Both scores positive | Good deal |
| Agreed | One score negative | Bad deal |
| No deal | A deal good for both was possible | Missed deal |
| No deal | No deal could benefit both | Correct no deal |

## 7. Evaluation: benchmarking the agents

After each negotiation, the agents' result is compared with the best deals that
were possible. This is a **multi-objective optimisation**: two goals (provider
score and customer score) under constraints.

| Optimisation part | In this project |
|---|---|
| Decision variables | The 8 contract terms (section 1) |
| Objectives | Maximise provider score; maximise customer score (section 4) |
| Constraints | Both scores > 0 (beat walk-away), fee ≤ customer budget, all risk rules pass (section 5) |
| Solution | The Pareto frontier: deals where neither side can gain without the other losing |
| Method | Grid search: every combination of allowed term values is scored |

[Design choice] Grid search is used because every term has a fixed list of values,
so the number of possible deals is finite (about 3.5 million valid deals per scenario) and
checking them all guarantees the true best deals are found.

### Steps
1. List every valid deal from the allowed values in section 1 (excluding combinations
   section 1 rules out, e.g. a lease engine without engines in scope).
2. Score each deal for both sides with the section 4 formulas.
3. Keep only acceptable deals (the zone of possible agreement).
4. Find the Pareto frontier among them.
5. Compare the agents' outcome with the frontier.

### Implementation
`src/benchmark.py` scores all valid deals at once with NumPy (about 8 seconds per
scenario). A self-test checks 300 random deals against `scoring.py`: identical results.

### Measures

| Measure | Meaning |
|---|---|
| Outcome | Good deal / bad deal / missed deal / correct no deal (section 6) |
| Value left on the table | How much better a deal for **both** sides existed |
| Provider gap | Best provider score among deals at least as good for the customer, minus the agents' provider score |
| Customer gap | Best customer score among deals at least as good for the provider, minus the agents' customer score |
| Rule violations | Any risk rule broken in the final deal |
| Gap shares | Each gap as a share of that side's best possible score, so personas of very different sizes can be compared |
| Efficiency | The deal's balanced score (provider profit ÷ provider's best + customer value ÷ customer's best) as a share of the highest balanced score of any deal. 100% = as good as it gets; missed deals 0%; bad deals not scored |
| On frontier | Neither side could have gained more than 1% of its best |

**Why the two sides are measured separately [Design choice, Day 2]:** for high-downtime
customers, avoided downtime makes the customer's score very large (e.g. ~$500M for
the industrial site, ~$1,000M for the data centre over 10 years) compared with the
provider's profit (a few $M). Adding the two scores together would let the customer
side dominate every comparison, so each side's gap is reported on its own, and
efficiency scores each side against its own best before combining them [Design choice, Day 4].

### Limitations
- "Best" means best **according to this model's formulas and assumptions**, not
  necessarily in the real world. Sensitivity checks on Day 4 test how much the
  findings depend on the assumptions.
- **Peaking pricing (found on Day 2):** without start costs, a peaker's maintenance
  cost was ~78% fixed, so the model favoured **fixed** pricing, the opposite of the
  expected priority (per-hour). Start-related wear was added on Day 2, raising the
  peaker's variable share from 22% to 33%. Its cost is still mostly fixed, so fixed or
  hybrid pricing may still score well; whether agents choose per-hour pricing is now a
  question for the experiments. The NREL start costs are a **lower bound**, so start
  wear may still be understated.

## 8. Negotiation protocol

| Rule | Value | Where it came from |
|---|---|---|
| Who opens | Sales makes the first offer | [Design choice] |
| Turn order | Sales (consulting the pricing analyst as often as it likes) → risk check → customer → next round | [Design choice] Fixed by the loop in `negotiate.py` |
| Risk review | Every sales offer, and any counter-offer sales accepts, is checked before the customer sees it; blocked offers go back to sales with the reviewer's note, up to 3 attempts per turn | [Design choice] |
| Customer actions | Accept, counter-offer, or walk away | [Design choice] |
| Sales actions | Offer, revise, accept the customer's counter-offer, or walk away | [Design choice] |
| Round limit | 12 rounds (one sales turn + one customer turn = one round); no agreement by then = no deal | [Assumption] Long enough to negotiate, short enough to control cost |
| Offer format | Every offer is a structured set of the 8 terms (section 1) plus a short message | [Design choice] Lets every offer be validated and scored |
| Invalid offers | Values outside section 1 are rejected and the agent is asked to try again | [Design choice] |
| Steps per turn | Up to 8 model calls per turn; reminded to respond on step 7, forced to respond on step 8 | [Design choice] Added Day 2 after an agent ran out of steps |
| Round number | Every message starts with "[Round X of 12]" so agents know how much time is left | [Design choice] |

## 9. Experiments

Setups are defined in `configs/setups.yaml` and run with one command, e.g.
`python src/negotiate.py midmerit B`. Each setup runs on the same scenarios (same
random seeds) so results can be compared fairly.

| Setup | Analyst | Sales calculator | Risk reviewer | Customer calculator | Model | Question |
|---|---|---|---|---|---|---|
| A (baseline) | Yes | — | Yes | Yes | Claude Haiku 5.5 | Reference point |
| B | Yes | — | **No** | Yes | Claude Haiku 5.5 | Does the guardrail prevent bad deals? |
| C | **No** | **No** | Yes | Yes | Claude Haiku 5.5 | Does cost analysis lead to better deals? |
| C2 (optional) | **No** | **Yes** | Yes | Yes | Claude Haiku 5.5 | Is a separate analyst better than giving sales the calculator? |
| D (taster) | Yes | — | Yes | Yes | **Claude Sonnet 5.5** | Does a stronger model negotiate better? |
| E (optional) | Yes | — | Yes | **No** | Claude Haiku 5.5 | Does the side with better analysis get the better deal? |

**Runs actually made (Day 5):** A, B and C: 30 per persona (360); C2 and E: 10 per persona (80); F: 10 per persona
(40); **480 in total, about $18**. **D was not run:** the first Sonnet attempt ran out of credit at round 10, and the
retry hit the account's monthly API spend limit. D was also the least clean comparison (it changes the model, forced
tool use and built-in thinking at once), so it was dropped and listed as future work.

**Planned runs (to fit the $30 budget):** 30 per persona for A, B and C (360 runs);
10 per persona for C2 and E (80 runs); about 5 mid-merit runs for D, as a taster
only, since Sonnet costs about 20× more per call. Day 2–3 test runs cost about
$0.03–0.05 per Haiku negotiation.

**Exploratory follow-up, added on Day 5 (after seeing results):**

| Setup | Analyst | Sales calculator | Risk reviewer | Customer calculator | Model | Question |
|---|---|---|---|---|---|---|
| F (exploratory) | Yes | — | Yes | Yes | Claude Haiku 5.5 | Does advice to reshape the deal reduce "structure lock-in"? |

F is A plus one paragraph in sales' brief: when stuck on the fee, try a different
structure (scope, length, availability, penalty cap, lease engine, pricing model or
escalation), ask the analyst to compare quite different structures, and make at least
one clearly different offer before walking away. It names no specific terms or numbers.

Why it was added: early setup A runs showed **structure lock-in**. Whichever side set the
deal's structure first fixed the frame, and both sides then haggled only on price within
it, even when that frame had almost no room for a deal (e.g. mid-merit: full scope over
5 years, while the best deals are engines only over 15 years). Because F was designed
after seeing results, it is reported as exploratory, not as part of the original plan.
Runs: 10 per persona, on seeds 1–10, the same customers as A's seeds 1–10 (paired comparison).

## 10. Event logging

Every action is saved as one labelled event in `logs/<setup>_<persona>_<time>.jsonl`
(`src/events.py`), used for the Day 6 analysis and the deal-room replay.

| Field | Meaning |
|---|---|
| seq, time | Order of events and timestamp |
| run_id, persona, setup, round | Which negotiation and when |
| agent, type | Who acted and what kind of event it was |
| location | Where the agent is in the deal room: customer_hq, sales_desk, pricing_lab, risk_office or meeting_room |
| details | Message, terms, calculator results, rules broken, final scores |

Event types: negotiation_start, ask_analyst, analyst_calc, analyst_reply,
sales_calc (C2 only), customer_calc, offer, counter, accept, walk_away, blocked,
blocked_out, deal_closed, no_deal. Blocked offers are logged as `blocked`, not as
offers, because they never reach the customer.

## 11. Known limitations (model frozen on Day 4)

- **Budget checks the year-1 fee only.** With high escalation, later fees can exceed
  it; the customer's calculator still counts the total cost over the contract.
- **Downtime assumes the guarantee is delivered.** Penalties account for the chance
  of missing it, but the customer's downtime losses do not.
- **High-downtime customers have very large scores** (hundreds of $M), so each
  side's gap is measured separately (section 7).
- **Start costs are a lower bound** (NREL), so start-related wear may be understated.
- **Single plant size** (105 MW) for all personas.
- **Downtime is assumed evenly spread** across running hours.
- **Setup D differs from A in more than the model.** Claude Sonnet 5.5 rejects forced
  tool use, so its agents choose whether to use a tool ("auto") and are reminded to reply
  through one; Haiku agents are forced to. Sonnet 5.5 also thinks before answering by
  default. D therefore compares "the stronger model as it runs", not the model alone.

These are documented rather than changed, so the model is not tuned after seeing
results.
