"""Descarga los precios de [038] desde Yahoo (hasta 2023-12-31). Uso: python scripts/download_e038.py"""
from qr.studies.e038_sma200_ucits import download

if __name__ == "__main__":
    download()
