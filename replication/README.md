# Replicación de estrategias publicadas

Primera pieza de la fábrica de estrategias: idea publicada → código fiel → ¿se reproducen las cifras? → ¿hay ventaja?

- `TEMPLATE.md`: ficha que se rellena antes de ejecutar (pre-registro) y después (resultado y veredicto).
- Código: `src/qr/replication/` (motor por operaciones e informe) y `src/qr/strategies/{ibs,abs_momentum}.py`.
- Ejecutar todo:

  ```
  python scripts/download_replication.py   # OHLC diario de Yahoo + T-bill, una vez
  python scripts/e019_replication.py       # informe en reports/replicacion_reel.md
  ```

| ID | Estrategia | Estado |
|---|---|---|
| 019a | IBS, S&P 500 | seguir investigando |
| 019b | Turnaround Tuesday, Dow 30 | seguir investigando (la ventaja es comprar pánicos: 2008 y 2020) |
| 019c | Ruptura del rango de 6 h, USD/JPY | sin datos: Dukascopy bloquea la descarga; pendiente de los datos de FX de IBKR |
| 019d | Momentum absoluto 12 m, Nasdaq 100 | seguir investigando (redundante con SMA200) |

Ideas nuevas por replicar: `BACKLOG.md`.
