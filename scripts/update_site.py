"""Build any missing race debriefs on this machine and push them to GitHub.

F1's timing server blocks cloud IPs (GitHub Actions gets HTTP 403), so the data
download runs here and GitHub only tests and publishes the site.

    python scripts/update_site.py              # build up to 6 missing races, commit, push
    python scripts/update_site.py --max 30     # backfill a whole season
    python scripts/update_site.py --no-push    # build and commit only

Run it weekly with Windows Task Scheduler (see README). Output is appended to
logs/update_site.log.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "update_site.log"


def log(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(*cmd: str, check: bool = True) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for stream in (res.stdout, res.stderr):
        for ln in stream.splitlines():
            if ln.strip() and "FutureWarning" not in ln and "warnings.warn" not in ln:
                log(f"  {ln}")
    if check and res.returncode != 0:
        raise SystemExit(f"Command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max", type=int, default=6, help="most races to build in one run")
    ap.add_argument("--year", type=int, help="season (default: current)")
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()

    log("=== update_site start")
    run("git", "pull", "--rebase", "--autostash")

    build = [sys.executable, "-m", "pitwall.debrief.build", "--missing", "--max", str(a.max)]
    if a.year:
        build += ["--year", str(a.year)]
    res = run(*build, check=False)
    if res.returncode != 0:
        log("Build failed for every race it tried; nothing committed.")
        return 1

    run("git", "add", "site")
    if run("git", "diff", "--cached", "--quiet", check=False).returncode == 0:
        log("No new race pages. Done.")
        return 0
    run("git", "commit", "-m", "Debrief: update site")
    if a.no_push:
        log("Committed (not pushed).")
        return 0
    run("git", "push")
    log("Pushed. GitHub Actions will test and publish the site.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
