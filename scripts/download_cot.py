"""[013] Descarga el COT y calcula percentiles por fecha de publicación. Uso: python scripts/download_cot.py"""
from qr.positioning.cot import build_cot

if __name__ == "__main__":
    for name, df in build_cot().items():
        ok = df["nc_pct"].dropna()
        print(f"{name}: {len(df)} informes, percentil desde {ok.index[0].date()} hasta {ok.index[-1].date()}")
