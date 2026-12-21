"""[028] Sube los ficheros procesados de 13F (no los XML) a la rama de trabajo para que la nube los lea.

Uso (en el worktree del PC):  python scripts/push_13f_data.py
"""
import subprocess

FILES = ["data/raw/13f/holdings.parquet", "data/raw/13f/filings.csv",
         "data/raw/13f/cusip_map.csv", "data/raw/13f/download_log.csv"]

if __name__ == "__main__":
    subprocess.run(["git", "add", "-f", *FILES], check=True)
    subprocess.run(["git", "commit", "-m", "[028] datos 13F procesados (holdings, filings, cusip_map, log)"], check=True)
    subprocess.run(["git", "push", "origin", "HEAD:claude/project-thread-90eyke"], check=True)
