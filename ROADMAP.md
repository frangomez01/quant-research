# ROADMAP (v2, desde 2026-12-20)

Fuente: instrucciones del proyecto del 2026-12-20 (opciones + posicionamiento). El roadmap anterior (v1, fases 1-7 de datos → paper) está archivado en [`docs/ROADMAP_v1.md`](docs/ROADMAP_v1.md); sus fases 1-5 están cerradas y son la base de todo lo de abajo.

**Regla de salida de cualquier fase:** tests en verde + resultado guardado en `reports/` + entrada en `RESEARCH_LOG.md`.

| # | Fase | Código | Entregable | Estado |
|---|------|--------|-----------|--------|
| 0 | Validación | `qr.validation`, `qr.reports` | Informe estándar por estrategia; reevaluar las estrategias previas | **Cerrada** ([027]): `qr.reports`, 0/9 pasan; ADX y selector sin efecto demostrable |
| 1 | Black-Scholes como EDP | `qr.options.pricing` | `pricing.py` con tests vs analítico + notebook de convergencia | **Cerrada** ([024]): 33 tests, notebook `notebooks/e024_bs_convergence.ipynb` |
| 2 | Volatilidad implícita | `qr.options.iv` | `iv.py` + superficie de SPY/QQQ | **Cerrada** ([025]): IV bid/ask, forward implícito, réplica del VIX |
| 3 | COT en el selector de régimen | `qr.positioning.cot` | Selector con y sin COT, OOS | **Cerrada**: no aporta ([013]) |
| 4 | Prima de riesgo de volatilidad | `qr.studies.e026_vrp` | Distribución de retornos, peor mes, DD (PUT, BXM) | **Cerrada** ([007] + [026]): VRP 4 pts, skew −9; nada a paper |
| 5 | 13F como filtro de universo | `qr.positioning.f13` | Momentum XS con y sin filtro 13F, OOS | **Cerrada** ([028]): no pasa; ΔSharpe +0,26 [−0,03, 0,53], explicado por "valores con ≥2 fondos", no por las compras |
| 6 | Paper trading IBKR | `qr.broker` | Informe mensual backtest vs ejecución | **En curso** ([029]): solo SMA200 2× ([016]) en paper; `scripts/paper_report.py` mensual; primera revisión con enero de 2027 |
| 7 | Decisión de capital real | — | Solo tras 3-6 meses de paper coherente | Pendiente |

## Ya hecho (roadmap v1, cerrado)
| RESEARCH_LOG | Qué | Código | Script |
|---|---|---|---|
| [001] | Datos (ETFs multi-activo + BTC), checks, holdout sellado desde 2024-01-01, B&H | `qr.data`, `qr.studies.e001_buy_and_hold` | `scripts/download_data.py` |
| [002] | Motor vectorizado t+1, costes, rf, métricas | `qr.backtest`, `qr.studies.e002_engine` | `scripts/e002_engine.py` |
| [003] | PSR/DSR, bootstrap estacionario, walk-forward, nula aleatoria | `qr.validation`, `qr.studies.e003_validation` | `scripts/e003_validation.py` |
| [004] | Baselines: vol targeting, TSMOM, SMA/SMA+ADX → 0/3 pasan | `qr.strategies.baselines`, `qr.studies.e004_baselines` | `scripts/e004_baselines.py` |
| [005] | Cartera defensiva: pasa riesgo (DD -17% vs -40%), no alpha | `qr.strategies.portfolio`, `qr.studies.e005_defensive_portfolio` | `scripts/e005_defensive_portfolio.py` |
| — | Fábrica: fichas YAML pre-registradas, registro de N, ranking por DSR (sin ideas ejecutadas aún) | `qr.factory`, `ideas/` | `scripts/run_idea.py` |

La fábrica queda congelada hasta cerrar la fase 0, tal como piden las instrucciones.

## Fase 0: Validación
Lo que ya existe en `qr.validation`: walk-forward (anchored/rolling), PSR/DSR con N global, bootstrap estacionario (Sharpe, ΔSharpe, MaxDD), nula de timing aleatorio, `validate()` → JSON.

Pendiente, en tareas cerrables:
1. **Informe estándar por estrategia** (`qr.reports`): a partir del JSON de `validate()` y de la equity, un Markdown + gráficos fijos (equity y DD vs B&H, IS vs OOS, IC bootstrap, DSR con N). Mismo formato para todo lo que venga después.
2. **Reevaluar las estrategias previas** que aún no están en este repo: RSI+Bollinger (rango), momentum cross-sectional y el selector de régimen (ADX + pendiente SMA50). SMA+ADX ya se reevaluó en [004]. Cada una con pre-registro en el RESEARCH_LOG antes de programarla (suben N).
   - Universos: Dow Jones y cripto/alto beta. Ojo: usar los componentes *actuales* del Dow mete survivorship; hay que usar la composición histórica o, como mínimo, declarar el sesgo.
3. **Informe comparativo** de todo lo anterior + entrada en el RESEARCH_LOG.

## Fases 1-7
El detalle (hipótesis, reglas de fechas, costes) está en las instrucciones del proyecto; aquí solo lo que afecta a la estructura:
- **Opciones** (`src/qr/options/`): fases 1, 2 y 4. Backtests siempre con bid/ask. Datos: índices CBOE (PUT, BXM) como proxy histórico; cadenas actuales de yfinance; después cadenas propias de IBKR guardadas hacia delante en `data/raw/options/`.
- **Posicionamiento** (`src/qr/positioning/`): fases 3 y 5. Toda serie indexada por fecha de publicación (COT: viernes; 13F: fecha de presentación en EDGAR). Datos en `data/raw/cot/` y `data/raw/13f/`.
- **Paper trading** (fase 6): `ib_async`, solo cuenta paper. Nunca órdenes reales.
