"""Conexión a IBKR limitada a paper y solo lectura.

Capas de protección, independientes entre sí:
1. Antes de abrir el socket: solo localhost y solo los puertos paper (lista blanca).
2. Tras conectar: todas las cuentas de la sesión deben ser DU...; si no, se desconecta.
   El puerto es configurable en TWS, así que por sí solo no demuestra que la sesión sea paper.
3. Los métodos que crean, cancelan o ejercen lanzan OrdersDisabledError, también en ib.client.
4. Fuera de este código: "Read-Only API" activado en TWS/Gateway.
"""
from __future__ import annotations

import re

from ib_async import IB, StartupFetch

PAPER_PORTS = {7497: "TWS paper", 4002: "IB Gateway paper"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
CLIENT_ID = 17
_PAPER_ACCOUNT = re.compile(r"DU[A-Z]?\d+")

IB_BLOCKED = ("placeOrder", "cancelOrder", "exerciseOptions", "reqGlobalCancel", "replaceFA",
              "whatIfOrder", "whatIfOrderAsync", "reqAutoOpenOrders")
CLIENT_BLOCKED = ("placeOrder", "cancelOrder", "exerciseOptions", "reqGlobalCancel", "replaceFA",
                  "reqAutoOpenOrders")


class PaperOnlyError(RuntimeError):
    """La conexión no es inequívocamente paper."""


class OrdersDisabledError(RuntimeError):
    """Este módulo es de solo lectura."""


def check_endpoint(host: str, port: int) -> None:
    if host not in LOCAL_HOSTS:
        raise PaperOnlyError(f"host {host!r} no permitido: solo localhost")
    if port not in PAPER_PORTS:
        raise PaperOnlyError(f"puerto {port} no permitido: solo {PAPER_PORTS}")


def check_accounts(accounts: list[str]) -> None:
    if not accounts:
        raise PaperOnlyError("la sesión no informa de ninguna cuenta")
    if not all(_PAPER_ACCOUNT.fullmatch(a) for a in accounts):
        raise PaperOnlyError("hay cuentas que no son paper (DU...): "
                             + ", ".join(mask(a) for a in accounts))


def mask(account: str) -> str:
    """DU1234567 -> DU*****67, para no dejar el número en logs."""
    return account[:2] + "*" * max(len(account) - 4, 0) + account[-2:]


def _blocked(name: str):
    def refuse(*args, **kwargs):
        raise OrdersDisabledError(f"{name} está desactivado: conexión de solo lectura")
    return refuse


class PaperIB(IB):
    """IB de ib_async con las protecciones de arriba. Uso: `with PaperIB().connect(port=4002) as ib`."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for name in CLIENT_BLOCKED:
            setattr(self.client, name, _blocked(f"client.{name}"))

    def connect(self, host: str = "127.0.0.1", port: int = 4002, clientId: int = CLIENT_ID,
                timeout: float = 10) -> PaperIB:
        return self._run(self.connectAsync(host, port, clientId, timeout))

    async def connectAsync(self, host: str = "127.0.0.1", port: int = 4002,
                           clientId: int = CLIENT_ID, timeout: float = 10) -> PaperIB:
        check_endpoint(host, port)
        if clientId == 0:
            raise ValueError("clientId=0 se vincula a las órdenes manuales de TWS; usa otro")
        await super().connectAsync(host, port, clientId, timeout, readonly=True,
                                   fetchFields=StartupFetch.POSITIONS | StartupFetch.ACCOUNT_UPDATES)
        try:
            check_accounts(self.managedAccounts())
        except PaperOnlyError:
            self.disconnect()
            raise
        return self


for _name in IB_BLOCKED:
    setattr(PaperIB, _name, _blocked(_name))
