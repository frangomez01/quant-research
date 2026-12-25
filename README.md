# quant-research

Research cuantitativo: backtesting validado, opciones y posicionamiento (COT/13F). Todo en backtest y paper; nunca órdenes reales.

**Por dónde empezar:** [`ROADMAP.md`](ROADMAP.md) (fases y estado) → [`RESEARCH_LOG.md`](RESEARCH_LOG.md) (hipótesis, resultados y decisiones, con fecha).

## Estructura

```
quant-research/
├── src/qr/                 # paquete Python: todo el código importable
│   ├── data/               # descarga, limpieza, checks de calidad, carga desde parquet
│   ├── strategies/         # estrategias: precios -> pesos objetivo; funciones puras, sin I/O
│   ├── backtest/           # motor (ejecución t+1), costes, métricas
│   ├── validation/         # IS/OOS, walk-forward, bootstrap, PSR/DSR, nulas aleatorias
│   ├── options/            # pricing, griegas, IV, VRP              (fases 1, 2, 4)
│   ├── positioning/        # COT y 13F: descarga, limpieza, features (fases 3, 5)
│   ├── broker/             # IBKR: solo paper y solo lectura; captura de cadenas
│   ├── reports/            # informe estándar por estrategia        (fase 0)
│   ├── studies/            # un módulo por entrada del log: eNNN_*.py <-> RESEARCH_LOG [NNN]
│   └── factory/            # fábrica: fichas pre-registradas, registro de N, ranking por DSR
├── scripts/                # puntos de entrada; solo llaman a qr.studies / qr.factory
├── tests/
├── data/                   # fuera de git
│   ├── raw/                # descargas tal cual (inmutable); subcarpetas cot/, 13f/, options/ cuando lleguen
│   ├── processed/          # parquet limpio y ajustado
│   └── holdout/            # sellado desde 2024-01-01: no se toca hasta la validación final
├── ideas/                  # fichas YAML pre-registradas + trials.csv (N global para el DSR)
├── experiments/            # salida de cada run de la fábrica (fuera de git)
├── reports/                # salidas de cada estudio: reports/eNNN_*.{csv,json}; figures/
├── notebooks/              # solo exploración y notebooks de convergencia; la lógica vive en src/
├── docs/                   # roadmaps archivados y notas de diseño
├── ROADMAP.md
└── RESEARCH_LOG.md
```

Las instrucciones del proyecto listan `data/ strategies/ options/ positioning/ backtest/ validation/ reports/` en la raíz. Aquí el código vive en `src/qr/<módulo>/` con esos mismos nombres: es un paquete instalable (`pip install -e .`), así los imports funcionan igual desde scripts, tests y notebooks sin tocar `sys.path`.

## Convención de nombres
Un experimento tiene un ID estable `NNN` que aparece en cuatro sitios:

| RESEARCH_LOG | Lógica | Script | Salida |
|---|---|---|---|
| `[004]` | `src/qr/studies/e004_baselines.py` | `scripts/e004_baselines.py` | `reports/e004_baselines.{json,csv}` |

Los números de fase cambian si cambia el roadmap; los IDs no. Las fichas de la fábrica (`ideas/NNN_*.yaml`) usan la misma numeración.

## Principios
- Las estrategias son funciones puras: `precios -> pesos`. El motor ejecuta siempre en t+1, así el look-ahead no depende de que cada estrategia lo haga bien.
- Datos con fecha de publicación: COT desde el viernes, 13F desde la fecha de presentación en EDGAR.
- Cada prueba suma al N global (`ideas/trials.csv` y cabecera del RESEARCH_LOG) para el Deflated Sharpe.
- Notebooks para mirar, `src/` para calcular.

## Uso
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,data]"
pytest

python scripts/download_ibkr.py              # [008] precios IBKR (2010+) + Yahoo (antes); con Gateway abierto
python scripts/download_cot.py               # [013] COT de la CFTC por fecha de publicación
python scripts/e013_cot.py                   # [013] poder predictivo y selector con/sin COT
python scripts/capture_chain.py              # [008c] captura diaria de SPY (solo actúa 11:00-11:30 ET)
python scripts/e009_etf_batch.py             # [009]-[012] cambio de mes, dual momentum, sectores, RSI+Bollinger
python scripts/download_data.py              # [001] descarga precios y rf, valida, sella holdout, B&H
python scripts/e002_engine.py                # [002] benchmarks por el motor (t+1, costes, rf)
python scripts/e003_validation.py            # [003] IC, PSR/DSR, nula aleatoria sobre benchmarks
python scripts/e004_baselines.py             # [004] vol targeting, TSMOM, SMA/ADX con walk-forward
python scripts/e005_defensive_portfolio.py   # [005] cartera defensiva pre-registrada
python scripts/e038_spy_chain_quality.py    # [038] cadenas de SPY 2008-2025: descarga (632 MB), hashes, marcas e informe
python scripts/e038_pricing.py                # [038] IV y griegas recalculadas y error de cada método (después del anterior)
python scripts/e038_backtest.py               # [038] bull call spread, regla base en 2008-2018
python scripts/run_idea.py ideas/NNN.yaml    # fábrica (ver ideas/README.md)
python scripts/run_idea.py --ranking

pip install -e ".[broker]"                   # requiere IB Gateway (4002) o TWS (7497) en sesión paper
python scripts/ibkr_check.py                 # cuenta, cotización y cadena de SPY -> data/raw/options/ibkr/
```
