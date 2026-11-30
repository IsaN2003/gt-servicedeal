# GT ServiceDeal

**AI agents negotiating gas turbine service contracts, benchmarked against the best deals that were possible.**

Four Claude-powered agents (a customer, a sales manager, a pricing analyst and a risk reviewer) negotiate long-term
service agreements for an aeroderivative gas turbine plant. Every deal they agree is scored for both sides and compared
with the best possible deals, found by scoring all ~3.5 million valid contracts. Across 480 negotiations, five team
setups and one exploratory follow-up show which parts of the team actually help.

> Personal portfolio project. Built with public cost data (EIA, NREL) and my own assumptions; no company data.



https://github.com/user-attachments/assets/1c0ee9fa-efe0-4fff-9fa8-2a54335df0d2


**▶ [Watch the negotiations live](https://isan2003.github.io/gt-servicedeal/visual/deal_room.html)**: four featured negotiations, replayable in your browser.

---

## The question

When AI agents negotiate a contract **without seeing each other's numbers**, how close do they get to the best
possible deals? And what helps: cost analysis, a compliance check, information for the customer, or better coaching?

## How it works

```
 persona + seed ─► customer agent ◄──── offers / counters ────► sales agent ──► pricing analyst (profit calculator)
 (hidden budget,       (savings                                      │
  downtime cost)        calculator)                                  └──► risk reviewer (blocks rule-breaking offers)
                                         │
                                  event log (JSONL)
                                         │
 benchmark: score all ~3.5M valid deals ─┴─► evaluation: outcome, gaps, efficiency ─► charts + deal room replay
```

**The contract.** Eight terms: annual fee, pricing model (fixed / hybrid / per-hour), escalation, length,
availability guarantee, penalty cap, scope (repairs / engines / rotables) and a lease engine during overhauls.
Every term has a fixed list of allowed values, so every offer can be scored.

**The customers.** Four personas on the same 105 MW plant, each a customer segment with a duty cycle:
industrial site, data centre (baseload), mid-merit utility and peaking utility. Each run varies hours,
downtime cost and budget by up to ±10% (a seed fixes the variation, so every setup meets the same customers).

**Scoring.** Both sides are scored over the contract life in today's money (NPV, 8%):
- **Provider profit:** fee minus maintenance cost for the scope, availability cost, lease engine, expected penalties
  and usage risk.
- **Customer value:** how much better off the customer is than with its alternative (paying for repairs itself at
  92% availability), counting fees, uncovered maintenance, downtime, penalties received and usage risk.

**The benchmark.** All valid deals are scored at once with NumPy (~8 s per customer). Deals acceptable to both sides
are filtered to the **Pareto frontier**: the deals where neither side can gain without the other losing.

**The measures.**
| Measure | Meaning |
|---|---|
| Outcome | Good deal, bad deal (one side worse off, over budget or a rule broken), missed deal (no deal although good deals existed) |
| Provider / customer gap | How much more each side could have had **without the other losing**, as a share of its best |
| Efficiency | The deal's score as a share of the best possible, with each side scored against its own best so both count equally |
| Split | What each side got, as a share of its best |

## The experiment

| Setup | What changes vs A | Question |
|---|---|---|
| **A** | Baseline: full team (Claude Haiku 5.5) | How well does the full team do? |
| **B** | No risk reviewer | Does the compliance check prevent bad deals? |
| **C** | No analyst, no calculator | How much does cost information matter? |
| **C2** | No analyst; sales has the calculator | Is a separate analyst better than sales doing its own sums? |
| **E** | Customer without a calculator | How much does the customer lose without the numbers? |
| **F** *(exploratory)* | Sales coached to reshape the deal, not just the fee | Does advice fix "structure lock-in"? |

Runs: 30 per persona for A, B and C; 10 per persona for C2, E and F, on the same customers (same seeds) so setups can
be compared run by run: **480 negotiations, about $18 of API cost**. All agents run on Claude Haiku 5.5. The model and
agent briefs were frozen before the experiment; F was added after seeing the first results and is reported as
exploratory.

## Findings

| Setup | Good deals | Bad deals | Missed | Efficiency (95% CI) |
|---|---|---|---|---|
| A full team | 48% | 2% | 50% | 18% (15–22%) |
| B no reviewer | 46% | 6% | 48% | 17% (14–21%) |
| C no cost info | 17% | 0% | 83% | 7% (4–9%) |
| C2 sales calculator | 40% | 0% | 60% | 15% (10–21%) |
| E customer no calculator | 28% | **30%** | 42% | 15% (8–22%) |
| F coached sales | 58% | 2% | 40% | 21% (15–27%) |

*Efficiency: the deal's score as a share of the best possible deal (missed deals count as 0%).*

**1. Even the full team captures only about a fifth of the available value.** Agents closed 80% of negotiations with
high-downtime customers (industrial site, data centre) at about 30% efficiency, and the best deal in the experiment
reached 55%. Utilities almost never closed: 27% of mid-merit and 3% of peaking negotiations.

**2. Sales prices on cost, not on value.** In every setup, deals cluster at ~5–10% of the provider's best and ~40–70%
of the customer's. Sales cannot see the customer's downtime cost, so it aims for a margin above cost. For a site losing
$150k per hour of downtime, reliability is worth far more: cheap levers worth tens of millions (longer contracts,
higher escalation, lower penalty caps) went unused.

**3. Structure lock-in.** Whoever set the deal's structure first fixed the frame, and both sides then traded small fee
steps inside it, even when that frame had almost no room for a deal. For utilities, the best deals (engines only,
15 years) were almost never proposed.

**4. Cost information matters most.** Without the analyst or a calculator (C), good deals fell from 57 to 20 and
efficiency to 7%; in 91 of 100 missed deals, sales walked away. Who holds the numbers matters less: sales with its own
calculator (C2) did about as well as sales with a separate analyst.

**5. Without the numbers, the customer gets exploited.** A customer without a calculator (E) signed 12 deals worse than
walking away, against none on the same customers in A. In those deals, the value moved to the provider.

**6. The compliance check prevents some bad deals, not bad outcomes.** Without the risk reviewer (B), bad deals rose
from 3 to 7, but efficiency was unchanged.

**7. Coaching helps where there is room, not where there isn't.** One paragraph telling sales to reshape the deal
before walking away (F) closed all 20 industrial and data centre negotiations and raised industrial efficiency from 31%
to 43%. Overall it was better than A on the same customers (21% vs 17%), but mid-merit and peaking utilities barely
changed: advice alone did not break structure lock-in where the room was narrow.

![How each negotiation ended](results/charts/outcomes.png)
![Efficiency by setup](results/charts/efficiency.png)
![Who won the split](results/charts/split.png)

## The deal room replay

`visual/deal_room.html` replays any negotiation: agents walk between the customer HQ, sales desk, pricing lab, risk
office and meeting room, with speech bubbles; beside it, every offer appears on a chart of both sides' results with the
Pareto frontier drawn in, so you can see how far the agents were from the best deals.

```bash
python src/export_replay.py logs/<negotiation>.jsonl [more logs ...]   # writes visual/replays.js
# then open visual/deal_room.html in a browser (no server needed)
```

## Running it

Requirements: Python 3.11+, an Anthropic API key.

```bash
pip install -r requirements.txt
echo ANTHROPIC_API_KEY=sk-ant-... > .env

python src/negotiate.py midmerit A 7               # one negotiation: persona, setup, seed
python src/run_experiment.py pilot                 # 9 runs, a quick end-to-end check
python src/run_experiment.py full --workers 6      # the full experiment (resumable)
python src/evaluate.py                             # logs -> results/results.csv
python src/analyze.py                              # charts -> results/charts/, results/summary.csv
python -m pytest                                   # unit tests (no API calls)
```

Runs are resumable (finished runs are skipped), stop starting new runs at `--max-cost`, and save a readable
transcript of every negotiation in `logs/transcripts/`.

## Project structure

```
configs/        contract terms, costs and rules (settings.yaml), personas, experiment setups
src/
  offer.py          the contract structure and its validation
  scoring.py        provider profit and customer value (NPV)
  agents.py         the four agents and their briefs
  negotiate.py      one negotiation: turn order, risk review, event log
  scenarios.py      seeded ±10% variation of each persona
  benchmark.py      all ~3.5M valid deals, scored at once; Pareto frontier; gaps
  evaluate.py       logs -> outcomes, gaps, efficiency, cost
  run_experiment.py batch runner (parallel, resumable, cost limit)
  analyze.py        charts and summary table
  export_replay.py  logs -> data for the deal room replay
tests/          unit tests (pytest)
docs/           design.md (every assumption and its source), research notes
visual/         deal room replay (HTML)
logs/           one JSONL event log per negotiation, plus transcripts
results/        results.csv, summary.csv, charts
```

## Limitations

- "Best" means best **according to this model**: costs, penalty probabilities and the customer's alternative are
  simplified, and several values are assumptions (each one is labelled in `docs/design.md`).
- High-downtime customers have very large values (hundreds of $M), driven by the downtime assumptions; each side is
  therefore measured against its own best.
- LLM outputs vary from run to run; results are averages over repeated runs with 95% confidence intervals. C2, E and
  F have 40 runs each, so only large differences from A are clear.
- F was designed after seeing early results (exploratory), so its result is a lead to test further, not a proof.

## Future work

- **A stronger model.** A planned Claude Sonnet 5.5 setup was not run (API spend limit). One exploratory Sonnet
  negotiation used levers the Haiku agents never tried, such as holding the year-1 fee while raising escalation, but
  was still negotiating after 10 rounds. Do stronger models break structure lock-in?
- **Value discovery.** Let sales ask about, or infer, what reliability is worth to the customer.
- **Structural help.** Give the analyst a tool that proposes alternative deal structures, not just prices them.

## How it was built

Built in a week as a portfolio project, with Claude as an AI coding partner. I designed the experiment, made the
modelling decisions and checked the results; the design decisions and their sources are documented in
`docs/design.md`.
