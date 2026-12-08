# quant-research

Proyecto de research cuantitativo desde cero. Ver `ROADMAP.md` (fases) y `RESEARCH_LOG.md` (diario de hipótesis y resultados).

## Estructura

```
quant-research/
├── src/qr/                 # paquete Python (todo el código importable)
│   ├── data/               # descarga, limpieza, checks de calidad, carga desde parquet
│   ├── strategies/         # cada estrategia: señal(t) -> posición objetivo; sin I/O
│   ├── backtest/           # motor: ejecución t+1, costes, PnL, métricas
│   ├── validation/         # IS/OOS, walk-forward, bootstrap, PSR/DSR, permutación
│   └── reports/            # tablas y gráficos a partir de resultados guardados
├── data/
│   ├── raw/                # descargas tal cual (inmutable, fuera de git)
│   ├── processed/          # parquet limpio y ajustado
│   └── holdout/            # datos sellados: NO se tocan hasta la fase 7
├── ideas/                  # fichas de idea pre-registradas + trials.csv (registro de pruebas, N global)
├── configs/                # (reservado)
├── experiments/            # salida de cada run: config + hash de datos + métricas JSON + equity CSV
├── reports/figures/        # gráficos finales
├── notebooks/              # solo exploración; nada de lógica que no esté en src/
├── tests/
├── RESEARCH_LOG.md
└── ROADMAP.md
```

## Principios
- Las estrategias son funciones puras: `precios -> posiciones`. El motor decide cuándo se ejecuta (siempre en t+1), así el look-ahead no depende de que cada estrategia lo haga bien.
- Cada run se guarda con su config y el número de prueba, para poder corregir por múltiples pruebas (DSR).
- Notebooks para mirar, `src/` para calcular.

## Uso
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,data]"
pytest
python scripts/download_data.py   # fase 1: descarga precios y rf, valida, sella holdout, B&H
python scripts/phase2_engine.py   # fase 2: benchmarks por el motor (t+1, costes, rf)
python scripts/phase3_validation.py   # fase 3: IC, PSR/DSR, nula aleatoria sobre benchmarks
python scripts/phase4_baselines.py    # fase 4: vol targeting, TSMOM, SMA/ADX con walk-forward
python scripts/phase5_portfolio.py    # fase 5: cartera defensiva pre-registrada
python scripts/run_idea.py ideas/NNN.yaml   # fase 6: fábrica (ver ideas/README.md)
python scripts/run_idea.py --ranking
```
