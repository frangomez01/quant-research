"""[028] Sube a la rama de trabajo los 13F procesados SIN CUSIP (el repo es público y los CUSIP
tienen licencia): posiciones por ticker, acciones, filings y log. No sube XML ni cusip_map.csv.

Uso (en el worktree del PC, HEAD detached):  python scripts/push_13f_data.py
"""
import subprocess

BRANCH = "claude/project-thread-90eyke"
FILES = ["data/raw/13f/holdings_tickers.parquet", "data/raw/13f/actions.parquet",
         "data/raw/13f/filings.csv", "data/raw/13f/download_log.csv"]


def git(*a):
    subprocess.run(["git", *a], check=True)


if __name__ == "__main__":
    git("fetch", "origin", BRANCH)
    git("merge", "--no-edit", "FETCH_HEAD")
    git("add", "-f", *FILES)
    git("commit", "-m", "[028] datos 13F procesados sin CUSIP (posiciones por ticker, acciones, filings, log)")
    git("push", "origin", f"HEAD:{BRANCH}")
