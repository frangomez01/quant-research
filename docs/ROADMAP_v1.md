# ROADMAP v1 (archivado 2026-12-20)

> Sustituido por [`ROADMAP.md`](../ROADMAP.md) (v2). Las entradas [001]-[005] del RESEARCH_LOG usan esta numeración de fases. Fases 1-5 cerradas; la 6 (fábrica) quedó implementada sin ideas ejecutadas; la 7 pasa a las fases 6-7 del v2.

Cada fase tiene un entregable verificable (tests en verde + resultado guardado + entrada en RESEARCH_LOG). No se pasa de fase sin cumplir el criterio de salida.

| # | Fase | Entregable | Criterio de salida |
|---|------|-----------|--------------------|
| 1 | Datos | `qr.data`: descarga, limpieza, parquet, checks | Tests de calidad pasan; B&H del universo reproducible |
| 2 | Motor de backtest | `qr.backtest`: ejecución t+1, costes, métricas | Tests sintéticos de sesgo pasan |
| 3 | Validación estadística | `qr.validation`: split, walk-forward, bootstrap, PSR/DSR | Estrategias aleatorias son rechazadas ~95% |
| 4 | Baselines | SMA, SMA+ADX, TSMOM, vol targeting vs B&H | Informe con DSR; veredicto por estrategia |
| 5 | Riesgo y cartera | sizing por volatilidad, combinación multi-activo, límites de DD | Cartera vs B&H y 60/40 en OOS |
| 6 | Fábrica de estrategias | registro idea → config → run → ranking con DSR | 5+ ideas de papers pasadas por el pipeline |
| 7 | Holdout + paper trading | test único en holdout sellado; paper 3 meses | Tracking error live vs backtest acotado |

## 1. Datos
**Concepto:** el 80% de los errores en backtesting vienen de los datos: precios sin ajustar por dividendos/splits, huecos, timestamps desalineados, survivorship.
- Universo inicial: ETFs líquidos multi-activo (SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC, VNQ) + BTC-USD como activo de alto beta. ETFs ⇒ sin survivorship de componentes (sí un sesgo leve de selección ex-post, se documenta).
- Datos diarios, cierre ajustado (total return) y OHLC sin ajustar para costes.
- Checks: fechas duplicadas, huecos > N días, retornos extremos (>|25%| en ETFs), precios ≤ 0, alineación de calendarios (cripto 7 días vs bolsa 5).
- **Sellar holdout:** guardar los datos desde 2024-01-01 en `data/holdout/` y que el loader por defecto no los devuelva.
- Entregable: `load_prices(universe, start, end)` + `buy_and_hold_metrics()` + tests.

## 2. Motor de backtest
**Concepto:** backtest vectorizado diario: la estrategia devuelve pesos objetivo con info hasta el cierre de t; el motor ejecuta en t+1. Costes proporcionales al turnover.
- Costes: comisión + medio spread + slippage en bps por clase de activo (p. ej. ETFs 2-5 bps total, cripto 10-30 bps), parametrizables.
- Métricas: Sharpe (anualizado, rf configurable), Sortino, maxDD y duración, CAGR, vol, turnover anual, exposición media, hit rate.
- Tests: random walk ⇒ Sharpe ≈ 0; señal que mira el futuro debe dar resultado espectacular **solo** si se desactiva el lag (test de que el lag funciona); costes=0 vs costes>0; B&H del motor = B&H calculado a mano.

## 3. Validación estadística
**Concepto:** un Sharpe de backtest es una estimación con error grande; con 10 años de datos diarios el error estándar del Sharpe anual es ≈ 0.3. Y si pruebas N variantes, el máximo esperado de N Sharpes nulos crece como √(2 ln N).
- Split IS/OOS fijo + walk-forward (anchored y rolling) con reoptimización.
- Bootstrap por bloques (stationary bootstrap) para IC del Sharpe y del maxDD.
- Probabilistic Sharpe Ratio y Deflated Sharpe Ratio (Bailey & López de Prado) usando N del RESEARCH_LOG.
- Test de permutación / señales aleatorias con mismo turnover.
- Entregable: `validate(strategy, config) -> report.json`. Test: 1000 estrategias aleatorias ⇒ DSR rechaza la gran mayoría.

## 4. Baselines (re-test de tu trabajo previo)
**Concepto:** antes de buscar ideas nuevas, medir con el pipeline nuevo lo que ya conoces y las anomalías mejor documentadas.
- SMA 20/50, SMA+ADX, selector de régimen (lo previo).
- Time-series momentum 12m (Moskowitz, Ooi, Pedersen 2012) multi-activo.
- Volatility targeting (Moreira & Muir 2017) sobre B&H.
- Expectativa honesta: en un índice de renta variable aislado, el trend following casi nunca bate a B&H en Sharpe; su valor suele ser reducir el maxDD. Donde sí suele aportar es en carteras multi-activo.

## 5. Riesgo y cartera
**Concepto:** el edge de una estrategia individual suele ser pequeño; el Sharpe se gana combinando fuentes poco correlacionadas y dimensionando por riesgo.
- Sizing inverse-vol / risk parity simple, vol target de cartera, límites de apalancamiento.
- Combinación de las señales que sobrevivan a fase 4. Benchmarks: B&H del universo equiponderado y 60/40.
- Stress test: 2008, 2020, 2022.

## 6. Fábrica de estrategias
**Concepto:** industrializar el ciclo idea → test sin perder el control de cuántas pruebas haces.
- Ficha de idea (hipótesis, fuente, predicción) → config YAML → run reproducible (`experiments/<run_id>/` con hash de datos y código) → ranking por DSR, no por Sharpe bruto.
- Fuentes de ideas: SSRN, Quantpedia, papers clásicos de factores.
- QuantConnect/LEAN: opcional y solo para portar las ganadoras (datos intradía, ejecución realista, paso a paper). Mantener el research en el motor propio porque es donde controlas los sesgos.

## 7. Holdout final y paper trading
**Concepto:** el holdout se usa **una vez**. Si falla, la estrategia se descarta; no se reajusta y se vuelve a probar.
- Test en `data/holdout/` de las 1-3 finalistas.
- Paper trading 3 meses (Alpaca o IBKR paper), comparando fills y PnL con el backtest del mismo periodo.
- Vías de monetización a evaluar aquí, no antes: DARWINs (Darwinex puntúa riesgo y consistencia, no solo retorno), señales, freelancing de backtesting/validación (la fase 3 es el portfolio más vendible).

## Supuestos a confirmar
1. Frecuencia diaria (no intradía) hasta fase 6.
2. Fuente de datos gratuita (yfinance/Stooq) para empezar; si da problemas, Tiingo o similar de pago bajo.
3. Universo de la fase 1 como arriba.
4. Holdout desde 2024-01-01.
5. Motor propio vectorizado en vez de vectorbt/backtrader/LEAN, porque el objetivo 1 es aprender y poder testear cada pieza.
