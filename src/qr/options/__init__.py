"""Opciones: pricing, griegas, volatilidad implícita y estudios de volatilidad.

Estado (ver ROADMAP):
- pricing.py   Fase 1 [024], hecho: Black-Scholes analítico + griegas; EDP por diferencias finitas
               (explícito, implícito, Crank-Nicolson), Monte Carlo, binomial, americana.
- iv.py        Fase 2 [025], hecho (+ chains.py: cadenas, forward implícito, arbitraje estático): IV por Newton/Brent desde cadenas reales; smile y superficie.
- vrp.py       Fase 4: prima de riesgo de volatilidad (IV vs vol realizada posterior).

Regla: cualquier backtest con opciones usa bid/ask, nunca el mid.
"""
