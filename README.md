# GT ServiceDeal

**AI agents negotiating gas turbine service contracts, benchmarked against the best deals that were possible.**

Four Claude-powered agents (a customer, a sales manager, a pricing analyst and a risk reviewer) negotiate long-term
service agreements for an aeroderivative gas turbine plant. Every deal they agree is scored for both sides and compared
with the best possible deals, found by scoring all ~3.5 million valid contracts. Six team setups (and one exploratory
follow-up) show which parts of the team actually help.

> Personal portfolio project. Built with public cost data (EIA, NREL) and my own assumptions; no company data.

![Deal room replay](visual/demo.gif)
<!-- TODO: record the replay (visual/deal_room.html) and save it as visual/demo.gif -->

---

## The question

When AI agents negotiate a contract **without seeing each other's numbers**, how close do they get to the best
possible deals? And what helps: cost analysis, a compliance check, a stronger model, or better coaching?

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
| **D** | Full team on Claude Sonnet 5.5 | Does a stronger model negotiate better? (taster: 2 runs) |
| **E** | Customer without a calculator | How much does the customer lose without the numbers? |
| **F** *(exploratory)* | Sales coached to reshape the deal, not just the fee | Does advice fix "structure lock-in"? |

Runs: 30 per persona for A, B and C; 10 per persona for C2, E and F; ~600 negotiations in total, about $25 of API cost.
The model and agent briefs were frozen before the experiment; F was added afterwards and is reported as exploratory.

## Findings

<!-- TODO: replace with final numbers after the full run (results/summary.csv) -->

**1. Agents usually reach a deal with high-downtime customers, but capture only about a third of the value.**
In setup A, around 80% of industrial and data centre negotiations closed, at about **31% efficiency**. Even the best
deal in the experiment reached only 55%.

**2. Value pricing: sales gives the value away.** Sales cannot see the customer's downtime cost, so it prices on
cost plus margin. For an industrial site losing $150k per hour of downtime, reliability is worth hundreds of millions;
deals typically gave the provider ~5–20% of its best and the customer ~40–80%. Cheap levers worth tens of millions
(longer contracts, higher escalation, lower penalty caps) went unused.

**3. Structure lock-in: they haggle over price, not over the shape of the deal.** Whoever sets the deal's structure
first fixes the frame, and both sides then trade small fee steps inside it, even when that frame has almost no room.
Mid-merit utilities missed most deals; the best deals (engines only, 15 years) were never proposed. Peaking plants,
with the least room to negotiate, almost never closed.

**4. Setup comparisons:** <!-- TODO: B, C, C2, D, E, F results -->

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
python -m pytest                                   # 38 unit tests (no API calls)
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
- Setup D differs from A in more than the model: Claude Sonnet 5.5 does not support forced tool use, so its agents
  choose when to use tools, and it thinks before answering by default. With 2 runs, D is a taster, not a result.
- LLM outputs vary from run to run; results are averages over repeated runs with 95% confidence intervals.

## How it was built

Built in a week as a portfolio project, with Claude as an AI coding partner. I designed the experiment, made the
modelling decisions and checked the results; the design decisions and their sources are documented in
`docs/design.md`.

## License

MIT — see LICENSE.