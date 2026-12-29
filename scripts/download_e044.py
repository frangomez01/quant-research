"""[044] Velas de 15 min de BTCUSDT, 2017-08 a 2023-12. Uso: python scripts/download_e044.py"""
from qr.data.binance import download

if __name__ == "__main__":
    df = download()
    gaps = df.index.to_series().diff().dropna()
    gaps = gaps[gaps > gaps.min()]
    print(len(df), df.index[0], df.index[-1], "huecos:", len(gaps), "mayor:", gaps.max())
