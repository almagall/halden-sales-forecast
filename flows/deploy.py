"""Deploy the weekly pipeline to Prefect Cloud's free managed machines, scheduled Mondays 7:13am Pacific.

    uv run python -m flows.deploy           # create or update the deployment (after git push)
    uv run python -m flows.deploy --review  # cloud runs retrain when due but leave promotion to you

Each run, Prefect starts a fresh machine, downloads the code from GitHub (main branch), installs the
packages pinned in requirements.txt, loads the settings from the halden-env secret, and runs the flow.
Cloud runs use whatever is pushed to GitHub, so push code changes before the next Monday.

Free (Hobby) limits: 10 compute hours a month, one run at a time, 2 GB memory. A weekly run takes
roughly 5-10 minutes including package installs, so a month uses well under an hour.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from prefect.blocks.system import Secret
from prefect.runner.storage import GitRepository
from prefect.schedules import Cron

from flows.weekly import weekly_pipeline

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/almagall/halden-sales-forecast.git"
POOL = "halden-managed"
DEPLOYMENT = "halden-weekly-monday"


def requirements() -> list[str]:
    """Pinned packages from uv.lock (the same versions as on the Mac, minus dev tools)."""
    path = ROOT / "requirements.txt"
    subprocess.run(
        ["uv", "export", "--no-dev", "--no-hashes", "--no-emit-project", "--no-header", "-o", str(path)],
        check=True, cwd=ROOT, capture_output=True,
    )
    lines = [ln.split("#")[0].strip() for ln in path.read_text().splitlines()]
    return [ln for ln in lines if ln and not ln.startswith("-")]


def ensure_pool():
    out = subprocess.run(["prefect", "work-pool", "inspect", POOL], capture_output=True, text=True)
    if out.returncode != 0:
        subprocess.run(["prefect", "work-pool", "create", POOL, "--type", "prefect:managed"], check=True)
        print(f"Created managed work pool {POOL}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--review", action="store_true", help="don't auto-promote retrained models")
    args = ap.parse_args()

    ensure_pool()
    try:
        credentials = {"access_token": Secret.load("halden-github-token")}
    except ValueError:
        credentials = None  # public repo
    source = GitRepository(url=REPO, branch="main", credentials=credentials)
    packages = requirements()
    weekly_pipeline.from_source(source=source, entrypoint="flows/weekly.py:weekly_pipeline").deploy(
        name=DEPLOYMENT,
        work_pool_name=POOL,
        schedule=Cron("13 7 * * 1", timezone="America/Los_Angeles"),
        parameters={"auto_promote": not args.review},
        # official Prefect image on Python 3.12, matching the Mac and uv.lock
        job_variables={"image": "prefecthq/prefect:3-python3.12", "pip_packages": packages},
        tags=["halden"],
        description="Weekly: load the week, dbt build, score, monitor, retrain when due.",
    )
    print(f"Deployed {DEPLOYMENT} to {POOL} ({len(packages)} pinned packages). Next run: Monday 7:13am Pacific.")


if __name__ == "__main__":
    main()
