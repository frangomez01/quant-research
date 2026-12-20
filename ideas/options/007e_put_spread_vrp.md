# [007e] Put spread vendido con filtro de VRP

**Evidencia previa: débil.** El filtro es intuitivo y muy popular en foros; no he encontrado un
estudio publicado y revisado que muestre que mejora el Sharpe neto del put-writing en el S&P.
Lo que hay son preprints (p. ej. arXiv 2508.16598, sobre opciones de 0-5 DTE) y blogs.

## Hipótesis económica
La VRP no es constante. Si la volatilidad implícita está por debajo de la realizada reciente,
el vendedor cobra poco por un riesgo que ya se está materializando: mejor no vender ese mes.
Contra-argumento serio: tras un pico de volatilidad la implícita suele quedarse alta mientras
la realizada cae, así que la prima puede ser mayor justo en los meses en que el filtro se queda
fuera (la realizada a 21 días todavía recoge el pico). Y esos mismos meses tienen la peor cola. Puede que el filtro solo cambie retorno por cola sin mejorar el Sharpe.

## Reglas exactas
- Igual que [007a](007a_put_spread.md), con una condición de entrada.
- **Señal** al cierre del día hábil ANTERIOR al roll: VRP = VIX/100 − vol realizada de SPY a 21
  días (desviación típica de log-retornos diarios × √252). Se vende ese mes solo si VRP > 0.
  Si no, el capital queda en T-bills hasta el roll siguiente.
- Sin umbral distinto de 0 y sin otras ventanas: un solo parámetro fijado de antemano (21 días,
  el horizonte de un mes de la vol realizada; el VIX mide 30 días naturales ≈ 21 hábiles).

## Costes
Los de 007a, solo los meses en que se opera.

## Riesgo de cola y drawdown
Sin literatura específica verificada. Se compara con 007a en los mismos meses: ΔSharpe con IC
bootstrap y MaxDD.

## Fidelidad del proxy: **la de 007a** (PUT), más una aproximación: el retorno del propio día de
roll se atribuye al mes anterior.

## Predicción (pre-registrada)
- Primario: **NO PASA**.
- Contra 007a: ΔSharpe con IC que incluye 0 → el filtro **no se adopta** (regla del proyecto:
  simple antes que complejo; un parámetro sin mejora demostrable sobra).

## Fuentes
- Carr y Wu (2009), "Variance Risk Premiums", Review of Financial Studies (la VRP varía en el tiempo).
- [Cboe/Bondarenko: VRP media 4,2 puntos 1990-2018](https://www.cboe.com/insights/posts/white-paper-shows-volatility-risk-premium-facilitated-higher-risk-adjusted-returns-for-put-index)
- [arXiv 2508.16598 (2025), put-writing con dimensionamiento por VIX](https://arxiv.org/html/2508.16598v1) — preprint, sin revisión
