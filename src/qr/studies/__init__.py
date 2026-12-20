"""Estudios: un módulo por entrada del RESEARCH_LOG (eNNN_<nombre>.py <-> [NNN]).

Cada módulo expone `run(...) -> int` que lee datos de `data/`, usa las piezas de
qr.strategies / qr.backtest / qr.validation y escribe en `reports/eNNN_*.{csv,json}`.
El script de `scripts/eNNN_*.py` solo lo llama. Toda la lógica es testeable aquí.
"""
