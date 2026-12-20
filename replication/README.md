# Replicación de estrategias publicadas

Primera pieza de la fábrica de estrategias: idea publicada → código fiel → ¿se reproducen las cifras? → ¿hay ventaja?

- `TEMPLATE.md`: ficha que se rellena antes de ejecutar (pre-registro) y después (resultado y veredicto).
- Código: `src/qr/replication/` (motor por operaciones e informe) y `src/qr/strategies/{ibs,abs_momentum}.py`.
- Ejecutar todo:

  ```
  python scripts/download_replication.py   # OHLC diario de Yahoo + T-bill, una vez
  python scripts/e016_replication.py       # informe en reports/replicacion_reel.md
  ```

| ID | Estrategia | Estado |
|---|---|---|
| 016a | IBS, S&P 500 | seguir investigando |
| 016b | Turnaround Tuesday, Dow 30 | pendiente (futuros YM) |
| 016c | Ruptura del rango de 6 h, USD/JPY | pendiente (Dukascopy) |
| 016d | Momentum absoluto 12 m, Nasdaq 100 | seguir investigando (redundante con SMA200) |

Ideas nuevas por replicar: `BACKLOG.md`.
