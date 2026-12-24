"""Cadenas diarias de SPY 2008-2025 (parquet de terceros): carga, marcas de calidad y forward ([038]).

Ninguna fila se borra. Cada una lleva `motivos` (suma de los bits de `REASONS`, 0 = válida) y
`motivo` (el primero que aplica), y cada día, sus propias marcas. Quien consuma los datos decide.

Convenciones
------------
- El fichero fecha los vencimientos antiguos en sábado. `last_trade` es la última sesión en la que se
  puede operar (el viernes, o el jueves si es festivo) y `dte` se cuenta hasta ella, no hasta el sábado.
- r es DGS3MO de FRED (rendimiento equivalente a bono) pasado a continuo, con el último dato
  ANTERIOR a cada fecha: el de hoy se publica mañana.
- El spot implícito por paridad usa los dividendos realmente pagados hasta el vencimiento. Sirve para
  diagnosticar los datos, no como señal.
- La paridad put-call es una igualdad solo en opciones europeas. En las de SPY, americanas, la prima
  de ejercicio anticipado de la put sesga el forward; con strikes cercanos y plazos cortos es pequeña.
"""
from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd
import yaml

from qr.data.calendar import sessions
from qr.data.store import DATA_DIR

ROOT = DATA_DIR.parent
CONFIG = ROOT / "config" / "options_spy.yaml"
REASONS = {"sesion_invalida": 1, "sin_bid": 2, "cruzada_o_bloqueada": 4, "horquilla": 8,
           "arbitraje_cota": 16, "arbitraje_vertical": 32}


class HashMismatch(ValueError):
    pass


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest()


def verify(folder: Path, expected: dict[str, str]) -> None:
    for name, want in expected.items():
        got = sha256(Path(folder) / name)
        if got != want:
            raise HashMismatch(f"{name}: SHA-256 {got}, se esperaba {want}")


def download(cfg: dict, root: Path = ROOT) -> Path:
    """Descarga lo que falte y verifica los hashes. DGS3MO no tiene hash fijo: FRED lo amplía a diario."""
    d = cfg["datos"]
    folder = root / d["carpeta"]
    folder.mkdir(parents=True, exist_ok=True)
    urls = {n: f"{d['base_url']}/{n}" for n in d["sha256"]} | {"DGS3MO.csv": d["fred_url"]}
    for name, url in urls.items():
        if not (folder / name).exists():
            tmp = folder / f"{name}.part"
            urllib.request.urlretrieve(url, tmp)
            tmp.rename(folder / name)
    verify(folder, d["sha256"])
    return folder


def connect(memory: str = "8GB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"set memory_limit='{memory}'")
    return con


def last_trade_days(expirations: pd.Series, known: pd.DatetimeIndex) -> pd.DataFrame:
    """Última sesión <= vencimiento. Dentro de `known` manda el calendario observado; después, el de regla."""
    cal = sessions()
    cal = known.union(cal[cal > known.max()])
    e = pd.DatetimeIndex(sorted(pd.to_datetime(expirations.unique())))
    return pd.DataFrame({"expiration": e, "last_trade": cal[cal.searchsorted(e, side="right") - 1]})


def register(con: duckdb.DuckDBPyConnection, cfg: dict, options: str, underlying: str, rates: str) -> None:
    """Tablas base: `und` (sesiones, cierre, dividendo, r), `exps` (última sesión) y la vista `raw`."""
    lo, hi = cfg["datos"]["desde"], cfg["datos"]["hasta"]
    con.execute(f"""create or replace table rates as
        select observation_date::date d, 2 * ln(1 + try_cast(DGS3MO as double) / 200) r
        from read_csv('{rates}', all_varchar = true) where try_cast(DGS3MO as double) is not null""")
    con.execute(f"""create or replace table und as
        select u.d, u.close, u.adj_close, u.div, rates.r from (
            select date::date d, close, adjusted_close adj_close, dividend_amount div
            from read_parquet('{underlying}')) u
        asof join rates on u.d > rates.d""")
    con.execute(f"""create or replace view raw as
        select date::date d, expiration::date expiration, strike, type, bid, ask, bid_size, ask_size, last, mark,
               volume, open_interest, implied_volatility file_iv, delta file_delta
        from read_parquet('{options}') where date::date between '{lo}' and '{hi}'""")
    known = pd.DatetimeIndex(con.sql("select d from und order by d").df()["d"])
    exps = last_trade_days(con.sql("select distinct expiration from raw").df()["expiration"], known)
    con.register("exps_df", exps)
    con.execute("create or replace table exps as select expiration::date expiration, last_trade::date last_trade "
                "from exps_df")


def flag_quotes(con: duckdb.DuckDBPyConnection, cfg: dict) -> None:
    """Tabla `q`: todas las filas con dte, medio (solo si hay dos lados) y las marcas que no necesitan spot."""
    f = cfg["filtros"]
    con.execute(f"""create or replace table q as
        select raw.*, e.last_trade, datediff('day', raw.d, e.last_trade)::int dte, u.close spot,
            case when bid > 0 and ask > bid then (bid + ask) / 2 end mid,
            (case when u.d is null then {REASONS['sesion_invalida']} else 0 end
             + case when coalesce(bid, 0) <= 0 then {REASONS['sin_bid']}
                    when coalesce(ask, 0) <= bid then {REASONS['cruzada_o_bloqueada']}
                    when ask - bid > {f['horquilla_min_abs']} + 1e-9
                         and (ask - bid) / ((ask + bid) / 2) > {f['horquilla_max_rel']} + 1e-9
                    then {REASONS['horquilla']} else 0 end)::int m0
        from raw join exps e using (expiration) left join und u using (d)""")


def implied_forwards(con: duckdb.DuckDBPyConnection, cfg: dict) -> None:
    """`fwd`: forward y spot implícitos por día y vencimiento. `days`: resumen y marcas de cada día."""
    p, m = cfg["paridad"], cfg["dias"]
    con.execute(f"""create or replace table fwd as
        with leg as (select d, expiration, last_trade, dte, strike, type, mid, ask - bid w, spot from q
                     where m0 = 0 and dte between 1 and 400 and abs(strike / spot - 1) <= {p['banda_strike']}),
        pc as (select c.d, c.expiration, c.last_trade, c.dte, c.strike k, c.mid - p.mid cp, (c.w + p.w) / 2 hw,
                      c.spot, u.r, exp(-u.r * c.dte / 365.0) df
               from leg c join leg p using (d, expiration, strike) join und u on u.d = c.d
               where c.type = 'call' and p.type = 'put')
        select d, expiration, any_value(last_trade) last_trade, any_value(dte) dte, any_value(spot) spot,
               any_value(r) r, count(*) n_pairs, median(k + cp / df) forward, median(hw) half_width,
               median(cp + k * df) + coalesce((select sum(u2.div * exp(-pc.r * (u2.d - pc.d) / 365.0)) from und u2
                    where u2.d > pc.d and u2.d <= pc.last_trade), 0) spot_implied
        from pc group by d, expiration, pc.last_trade, pc.r having count(*) >= {p['min_pares']}""")
    con.execute("""create or replace table same as
        with s as (select d, lag(d) over (order by d) prev from (select distinct d from q))
        select a.d, avg((a.bid = b.bid and a.ask = b.ask)::int) repeated
        from q a join s on s.d = a.d join q b on b.d = s.prev and b.expiration = a.expiration
             and b.strike = a.strike and b.type = a.type
        where a.mid > 0.5 group by a.d""")
    con.execute(f"""create or replace table days as
        with g as (select d, median(spot_implied) spot_implied, count(*) n_exp from fwd
                   where dte between {p['dte_min']} and {p['dte_max']} group by d),
        w as (select d, median((ask - bid) / mid) atm_spread from q
              where mid is not null and dte between 20 and 60 and abs(strike / spot - 1) <= {p['banda_strike']}
              group by d),
        n as (select d, count(*) n_rows, any_value(spot) spot from q group by d)
        select n.d, n.n_rows, n.spot, g.spot_implied, g.n_exp, 1e4 * (g.spot_implied / n.spot - 1) gap_bps,
               w.atm_spread, same.repeated,
               n.spot is null no_session,
               coalesce(abs(1e4 * (g.spot_implied / n.spot - 1)) > {m['desajuste_max_pb']}, false) flag_gap,
               coalesce(w.atm_spread > {m['horquilla_atm_max']}, false) flag_spread,
               coalesce(same.repeated > {m['repetidas_max']}, false) flag_repeated
        from n left join g using (d) left join w using (d) left join same using (d) order by d""")


def flag_arbitrage(con: duckdb.DuckDBPyConnection, cfg: dict) -> None:
    """Vista `flagged`: añade las cotas de no arbitraje, siempre a precios ejecutables.

    Cota: comprar al ask y ejercer ya da dinero (ask < valor intrínseco), o el bid supera el máximo
    posible (spot en la call, strike en la put). Tiene que incumplirse tanto con el cierre como con el
    spot implícito del día: las opciones de SPY cotizan hasta las 16:15 y el cierre es de las 16:00, y el
    implícito se desvía si el dividendo pagado no fue el esperado (diciembre de 2012). Vertical: entre strikes contiguos con dos
    lados, comprar la opción que vale más y vender la que vale menos cobra dinero, o venderlo
    ingresa más que el ancho. No se sabe cuál de las dos cotizaciones está mal: se marcan ambas.
    """
    tol = cfg["filtros"]["arbitraje_tol"]
    rs = " ".join(f"when motivos & {bit} > 0 then '{name}'" for name, bit in REASONS.items())
    con.execute(f"""create or replace view flagged as
        with s as (select q.*, days.spot_implied, least(q.spot, days.spot_implied) s_lo,
                          greatest(q.spot, days.spot_implied) s_hi,
                          case when type = 'call' then 1 else -1 end sg from q join days using (d)),
        c as (select *, (mid is not null and case when type = 'call'
                    then ask < s_lo * (1 - {tol}) - strike or bid > s_hi * (1 + {tol})
                    else ask < strike - s_hi * (1 + {tol}) or bid > strike end) cota from s),
        ok as (select d, expiration, type, strike, bid, ask, sg,
                      lead(strike) over w k2, lead(bid) over w b2, lead(ask) over w a2
               from c where m0 = 0 and not cota window w as (partition by d, expiration, type order by strike)),
        v as (select d, expiration, type, strike, k2 from ok
              where (sg = 1 and (ask < b2 - 1e-9 or bid - a2 > k2 - strike + 1e-9))
                 or (sg = -1 and (a2 < bid - 1e-9 or b2 - ask > k2 - strike + 1e-9))),
        bad as (select d, expiration, type, strike from v union select d, expiration, type, k2 from v),
        m as (select c.* exclude (m0, cota, sg, s_lo, s_hi),
                     m0 + case when cota then {REASONS['arbitraje_cota']} else 0 end
                     + case when bad.d is not null then {REASONS['arbitraje_vertical']} else 0 end motivos
              from c left join bad using (d, expiration, type, strike))
        select *, case when motivos = 0 then 'valida' {rs} end motivo from m""")


def write(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    """Un parquet por año con todas las filas y sus marcas, más `forwards` y `days`."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"""copy (select *, year(d) y from flagged) to '{out / 'chains'}'
        (format parquet, partition_by (y), overwrite true, compression zstd)""")
    for t in ("fwd", "days", "und"):
        con.execute(f"copy (select * from {t} order by all) to '{out / (t + '.parquet')}' (format parquet)")


def build(cfg: dict, root: Path = ROOT) -> duckdb.DuckDBPyConnection:
    """Descarga si falta, verifica, marca y guarda. Devuelve la conexión con la vista `chains`."""
    raw = download(cfg, root)
    out = root / cfg["datos"]["salida"]
    con = connect()
    register(con, cfg, str(raw / "SPY_options.parquet"), str(raw / "SPY_underlying.parquet"),
             str(raw / "DGS3MO.csv"))
    flag_quotes(con, cfg)
    implied_forwards(con, cfg)
    flag_arbitrage(con, cfg)
    write(con, out)
    con.execute(f"create or replace view chains as select * from read_parquet('{out}/chains/*/*.parquet')")
    return con
