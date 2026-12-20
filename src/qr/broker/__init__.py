"""Conexión con Interactive Brokers: solo cuenta paper y solo lectura.

- paper.py    PaperIB: conexión que rechaza puertos live, cuentas que no son paper y órdenes.
- chains.py   descarga y guardado de cadenas de opciones propias (data/raw/options/ibkr/).

Requiere TWS o IB Gateway abierto con sesión paper. Instalación: pip install -e ".[broker]"
"""
