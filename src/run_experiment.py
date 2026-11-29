"""Batch runner (Day 5): runs many negotiations, several at a time.

Usage:  python src/run_experiment.py pilot               (9 runs: a quick end-to-end check)
        python src/run_experiment.py full                (the whole experiment, ~445 runs)
        python src/run_experiment.py full --setups A B   (only some setups)
        python src/run_experiment.py full --workers 6 --max-cost 10
        python src/run_experiment.py full --dry-run      (just show what would run)
        python src/run_experiment.py full --setups F     (the exploratory coaching setup)

- Resumable: a run whose log already exists in logs/ is skipped, so if the batch stops
  (crash, Ctrl+C, spend limit), just run the same command again.
- Each negotiation runs in its own process; its printed transcript is saved to
  logs/transcripts/ instead of the screen, so parallel runs don't get mixed up.
- Stops starting new runs once the API cost so far reaches --max-cost.
"""
import argparse
import contextlib
import json
import time
from concurrent.futures import ProcessPoolExecutor, FIRST_COMPLETED, wait
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
TRANSCRIPT_DIR = LOG_DIR / "transcripts"
PERSONAS = ["industrial", "midmerit", "peaking", "datacentre"]

# The experiment plan (design.md, section 9): (setup, personas, seeds).
# Seeds are shared across setups, so every setup meets exactly the same customers.
PLANS = {
    "pilot": [("A", PERSONAS, [1]),
              ("B", ["midmerit"], [1]), ("C", ["midmerit"], [1]), ("C2", ["midmerit"], [1]),
              ("D", ["midmerit"], [1]), ("E", ["midmerit"], [1])],
    "full": [("A", PERSONAS, range(1, 31)), ("B", PERSONAS, range(1, 31)), ("C", PERSONAS, range(1, 31)),
             ("C2", PERSONAS, range(1, 11)), ("E", PERSONAS, range(1, 11)),
             ("D", ["midmerit"], range(1, 6)),
             # exploratory follow-up (Day 5): same customers as A's seeds 1-10, for a paired comparison
             ("F", PERSONAS, range(1, 11))],
}


def planned_runs(plan: str, only_setups=None) -> list[tuple]:
    runs = [(setup, persona, seed) for setup, personas, seeds in PLANS[plan]
            for persona in personas for seed in seeds]
    return [r for r in runs if not only_setups or r[0] in only_setups]


def already_done(setup: str, persona: str, seed: int) -> bool:
    """True if a finished log exists for this run (ends with deal_closed or no_deal)."""
    for path in LOG_DIR.glob(f"{setup}_{persona}_s{seed}_*.jsonl"):
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        if lines and json.loads(lines[-1])["type"] in ("deal_closed", "no_deal"):
            return True
    return False


def run_one(setup: str, persona: str, seed: int) -> dict:
    """Runs one negotiation in a worker process, with its transcript saved to a file."""
    from negotiate import run_negotiation          # imported here: each worker process loads it itself
    from evaluate import api_cost
    TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)
    start = time.time()
    # buffering=1: written line by line, so a transcript can be followed while the run is going
    with open(TRANSCRIPT_DIR / f"{setup}_{persona}_s{seed}.txt", "w", encoding="utf-8", buffering=1) as f, \
            contextlib.redirect_stdout(f):
        result = run_negotiation(persona, setup, seed)
    return {"outcome": "deal" if result["deal"] else "no deal", "rounds": result["rounds"],
            "cost": api_cost(result["model"], result["usage"]), "seconds": time.time() - start}


def main():
    parser = argparse.ArgumentParser(description="Run many negotiations.")
    parser.add_argument("plan", choices=PLANS.keys())
    parser.add_argument("--setups", nargs="*", help="only these setups, e.g. A B C")
    parser.add_argument("--workers", type=int, default=4, help="negotiations running at the same time")
    parser.add_argument("--max-cost", type=float, default=30.0, help="stop starting new runs at this API cost ($)")
    parser.add_argument("--dry-run", action="store_true", help="only show what would run")
    args = parser.parse_args()

    runs = planned_runs(args.plan, args.setups)
    todo = [r for r in runs if not already_done(*r)]
    print(f"Plan '{args.plan}': {len(runs)} runs, {len(runs) - len(todo)} already done, {len(todo)} to run "
          f"({args.workers} at a time, stopping new runs at ${args.max_cost:.2f})")
    if args.dry_run or not todo:
        return

    spent, finished, failed = 0.0, 0, []
    started = time.time()
    queue = list(todo)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        running = {}
        while queue or running:
            # keep the pool full, unless the cost limit has been reached
            while queue and len(running) < args.workers and spent < args.max_cost:
                run = queue.pop(0)
                running[pool.submit(run_one, *run)] = run
            if not running:
                break
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                setup, persona, seed = running.pop(future)
                finished += 1
                label = f"[{finished}/{len(todo)}] {setup:<2} {persona:<10} seed {seed:<2}"
                try:
                    r = future.result()
                    spent += r["cost"]
                    print(f"{label} {r['outcome']:<8} {r['rounds']:>2} rounds  {r['seconds']:>4.0f}s  "
                          f"${r['cost']:.3f}   total ${spent:.2f}", flush=True)
                except Exception as e:          # one failed run shouldn't stop the batch; rerun to retry it
                    failed.append((setup, persona, seed))
                    print(f"{label} FAILED: {type(e).__name__}: {e}", flush=True)
                    if "credit balance" in str(e) or "authentication" in str(e).lower():
                        # every other run would fail the same way, so stop starting new ones
                        print("Stopping: out of API credits (or the API key is invalid). "
                              "Fix that, then rerun the same command.", flush=True)
                        queue.clear()

    minutes = (time.time() - started) / 60
    print(f"\nFinished {finished - len(failed)} runs in {minutes:.0f} min, API cost ${spent:.2f}.")
    if failed:
        print(f"{len(failed)} failed (rerun the same command to retry them): {failed}")
    if queue:
        print(f"Stopped at the ${args.max_cost:.2f} cost limit with {len(queue)} runs left; "
              f"rerun with a higher --max-cost to continue.")
    print("Next: python src/evaluate.py")


if __name__ == "__main__":       # required on Windows for worker processes
    main()
