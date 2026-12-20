"""Opciones: pricing, griegas, volatilidad implícita y estudios de volatilidad.

Previsto (ver ROADMAP):
- pricing.py   Fase 1: Black-Scholes analítico + griegas; EDP por diferencias finitas
               (explícito, implícito, Crank-Nicolson), Monte Carlo, binomial, americana.
- iv.py        Fase 2: IV por Newton/Brent desde cadenas reales; smile y superficie.
- vrp.py       Fase 4: prima de riesgo de volatilidad (IV vs vol realizada posterior).

Regla: cualquier backtest con opciones usa bid/ask, nunca el mid.
"""
