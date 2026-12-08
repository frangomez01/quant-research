# RESEARCH_LOG

Una entrada por experimento o decisión. Se escribe ANTES de ver resultados la parte de hipótesis y criterio de éxito (pre-registro); después, resultado y conclusión. No se borran entradas fallidas: cuentan como pruebas para el DSR.

**Contador global de pruebas (N):** 0
**Holdout sellado:** desde 2024-01-01 (provisional, ver ROADMAP fase 1). No usado.

---

## Plantilla

### [ID] Título corto — YYYY-MM-DD
- **Fase:** 
- **Hipótesis económica:** por qué debería existir el efecto (quién pierde dinero al otro lado, qué riesgo se cobra, qué fricción/comportamiento lo explica).
- **Predicción falsable:** qué métrica, en qué datos, con qué umbral. Ej.: "Sharpe OOS neto de costes > Sharpe B&H + 0.2 y maxDD < 0.7·maxDD B&H".
- **Diseño:**
  - Universo y periodo (IS / OOS / walk-forward):
  - Parámetros y cuántas variantes se prueban (suman a N):
  - Costes (comisión, spread, slippage):
  - Benchmark: buy & hold del mismo universo
- **Resultado:** tabla IS vs OOS vs B&H (Sharpe, maxDD, CAGR, turnover, exposición), PSR/DSR, IC bootstrap. Enlace a `experiments/<run_id>/`.
- **Conclusión:** ¿se rechaza la hipótesis? ¿Qué aprendí? ¿Señales de overfitting (IS >> OOS, sensibilidad alta a params)?
- **Siguiente paso:**

---

## Entradas

### [000] Arranque desde cero — 2026-12-08
- **Fase:** 0
- **Decisión:** no se reutiliza el pipeline anterior. Se reimplementa con motor propio y tests para que cada pieza esté verificada.
- **Lo que sabemos del trabajo previo (no validado en este repo):** SMA+ADX mejoraba Sharpe en Dow, no en cripto; selector de régimen ADX+pendiente SMA50 mejoraba OOS en Dow y empeoraba en cripto; nada batía a B&H. Se tratarán como hipótesis a re-testear en fase 4, no como hechos.
- **Siguiente paso:** fase 1 (datos) tras OK.

### [001] Fase 1: datos y benchmark buy & hold — 2026-12-08
- **Fase:** 1 (infraestructura, no cuenta como prueba de estrategia: N no cambia)
- **Qué se hizo:** `qr.data` (descarga Yahoo, checks de calidad, parquet, holdout sellado ≥ 2024-01-01, alineación de calendario cripto/bolsa), `qr.backtest.metrics` y `benchmarks` (B&H por activo y EW mensual). 13 tests sobre datos sintéticos.
- **Resultado:** pendiente de ejecutar `scripts/download_data.py` con red (la nube de trabajo no llega a Yahoo/Stooq).
- **Conclusión:** pendiente.
