"""Run the full calendar under several seeds and show every check side by side.

Planted stories should hold for any seed, not just a lucky one.

    uv run python -m simulator.tune --seeds 1 2 3
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from .checks import Data, run_checks
from .engine import Engine, load_scenario
from .local_run import collect


def one(seed: int):
    sc = load_scenario()
    sc["seed"] = seed
    eng = Engine(sc)
    tables = collect(eng, sc["calendar"]["sim_end"])
    res = run_checks(Data(tables, sc))
    return seed, [(r.story, r.measure, r.value, r.target, r.passed) for r in res]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    args = ap.parse_args()
    with ProcessPoolExecutor() as ex:
        out = list(ex.map(one, args.seeds))
    rows = {}
    for seed, res in out:
        for story, measure, value, target, passed in res:
            key = (story.split(" ")[0], measure, target)
            mark = "" if passed is None else ("✓" if passed else "✗")
            rows.setdefault(key, {})[seed] = f"{mark}{value}"
    df = pd.DataFrame(rows).T
    pd.set_option("display.width", 250, "display.max_colwidth", 60, "display.max_rows", 200)
    print(df.to_string())
    for seed, res in out:
        print(f"seed {seed}: {sum(p is not None and not p for *_, p in res)} failed")


if __name__ == "__main__":
    main()
