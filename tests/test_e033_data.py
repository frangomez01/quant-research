"""[033] Contrato activo, limpieza de velas vacías y emparejamiento de señales."""
import pandas as pd

from qr.studies.e033_ict_data import active_contract, join_active, match


def contract(vols, px):
    idx = pd.DatetimeIndex([f"2026-12-{d:02d} {h}" for d in range(7, 7 + len(vols)) for h in ("15:00", "15:01")], tz="UTC")
    v = [x for vol in vols for x in (vol, 0)]
    return pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": v}, index=idx).astype(float)


def test_roll_con_el_volumen_de_la_vispera_y_sin_vuelta_atras():
    c = {"20261218": contract([9, 2, 9, 9], 1), "20270319": contract([1, 5, 1, 1], 2)}
    a = active_contract(c)
    assert a.tolist() == ["20261218", "20270319", "20270319"]      # la 1ª sesión se descarta
    j = join_active(c, a)
    assert j["close"].tolist() == [1, 2, 2] and (j["volume"] > 0).all()


def test_emparejar_senales():
    def f(times, side=1):
        return pd.DataFrame({"side": side, "t": pd.to_datetime(times, utc=True)})
    a = f(["2026-12-01 15:00", "2026-12-01 15:10"])
    assert match(a, f(["2026-12-01 15:02", "2026-12-01 15:13"]), "t") == 1
    assert match(a, f(["2026-12-01 15:00"], -1), "t") == 0
    assert match(a, f(["2026-12-01 15:01"]), "t") == 1             # una a una
