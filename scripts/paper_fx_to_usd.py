"""Una sola vez: convierte el saldo EUR de la cuenta PAPER a USD (orden de mercado EUR.USD en IDEALPRO).

Motivo ([016]): con saldo en EUR, comprar SPY 2× pide prestados ~2× en USD en vez de 1× y añade riesgo EUR/USD
que el backtest no tiene. Solo paper (mismas protecciones que qr.paper.sma200). Uso:
    python scripts/paper_fx_to_usd.py            (muestra lo que haría)
    python scripts/paper_fx_to_usd.py --enviar   (envía la orden en la cuenta paper)
"""
from __future__ import annotations

import math
import sys

from ib_async import Forex, MarketOrder

from qr.paper.sma200 import PaperTrader

if __name__ == "__main__":
    t = PaperTrader()
    try:
        cash = {v.currency: float(v.value) for v in t.ib.accountValues(t.account) if v.tag == "CashBalance"}
        eur = math.floor(cash.get("EUR", 0.0) * 0.995)  # margen para comisiones
        print({k: round(v) for k, v in cash.items() if k != "BASE"}, "-> vender EUR", eur)
        if eur > 0 and "--enviar" in sys.argv:
            c = t.ib.qualifyContracts(Forex("EURUSD"))[0]
            tr = t.ib.placeOrder(c, MarketOrder("SELL", eur, account=t.account, orderRef="qr-fx"))
            t.ib.sleep(5)
            print("estado:", tr.orderStatus.status)
    finally:
        t.disconnect()
