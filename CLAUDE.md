# quant-research

Investigación cuantitativa: datos, backtest, validación y paper trading. Nunca dinero real.

## Antes de empezar
- Lee `RESEARCH_LOG.md` (hipótesis, decisiones y resultados con fecha) y `ROADMAP.md`.
- Cada estudio tiene un ID: `[NNN]` en el log = `src/qr/studies/eNNN_*.py` = `scripts/eNNN_*.py` = `reports/eNNN_*`.

## Reglas
- Escribe en el log la hipótesis, las reglas y el criterio de éxito ANTES de ver resultados. No se borran entradas fallidas.
- Métrica principal: Sharpe y MaxDD fuera de muestra y netos de costes, contra buy & hold. Con varias variantes, DSR y bootstrap.
- Holdout: se abre una sola vez, con el visto bueno de fran.
- Repo público: no subir datos ni precios de IBKR o Yahoo, ni secretos. `data/` está en `.gitignore`.
- IBKR: solo cuenta paper (`qr.broker.paper.PaperIB`, solo lectura).

## Comandos
- `pip install -e ".[dev,data,broker]"`
- `python -m pytest -q`

## Estudios intradía
- **[033] ICT bias + SMT + IFVG (NQ/ES, 1 min): DESCARTADA** en desarrollo, -0,25 R netos por operación (IC 95% -0,40 a -0,10), 298 operaciones. Hipótesis: la perforación de un mínimo de NQ que ES no confirma es liquidez forzada y revierte. No hay señal medible; no probar más variantes. Informe en `reports/e033_informe.md`.
- Velas de 1 min de IBKR: `scripts/e033_download_ibkr.py`. Los CFD (desde 2012) solo tienen MIDPOINT y en 2013 hay mechas erróneas; los futuros (desde finales de 2024) traen velas de relleno con volumen 0.
