"""[038] Fase 1 del módulo de spreads: calidad de las cadenas diarias de SPY 2008-2025.

Solo describe los datos. No calcula resultados de ninguna estrategia, tampoco en 2022-2025.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

from qr.data.store import DATA_DIR
from qr.options.spy_eod import REASONS, build, load_config

REPORTS_DIR = DATA_DIR.parent / "reports"
ZONE = "type = 'call' and dte between 7 and 45 and strike / spot between 0.97 and 1.06"


def by_year(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Filas, sesiones y filas marcadas por año. `motivo` es excluyente: las columnas suman las descartadas."""
    cols = ", ".join(f"count(*) filter (where motivo = '{r}') as {r}" for r in REASONS)
    return con.sql(f"""
        with c as (select year(d) y, count(*) filas, count(distinct d) filter (where spot is not null) sesiones,
                          {cols}, count(*) filter (where motivos = 0) validas,
                          median((ask - bid) / mid) filter (where motivos = 0) horquilla_mediana
                   from chains group by 1),
        u as (select year(d) y, count(*) esperadas from und
              where d between (select min(d) from chains) and (select max(d) from chains) group by 1),
        z as (select year(d) y, avg((motivos = 0)::int) zona_validas,
                     median((ask - bid) / mid) filter (where motivos = 0) zona_horquilla,
                     median(ask - bid) filter (where motivos = 0) zona_horquilla_usd
              from chains where {ZONE} group by 1)
        select c.y, filas, esperadas - sesiones faltan, c.* exclude (y, filas), z.* exclude (y)
        from c join u using (y) join z using (y) order by y""").df().set_index("y")


def missing_sessions(con: duckdb.DuckDBPyConnection) -> list[str]:
    return con.sql("""select d::varchar d from und where d not in (select distinct d from chains)
        and d between (select min(d) from chains) and (select max(d) from chains) order by d""").df()["d"].tolist()


def flagged_days(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.sql("""select d::varchar dia, no_session, flag_gap, flag_spread, flag_repeated, n_rows, spot,
        gap_bps, atm_spread from days where no_session or flag_gap or flag_spread or flag_repeated order by d""").df()


def next_day_gaps(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """De las calls de la zona válidas hoy, cuántas no aparecen o están marcadas en la sesión siguiente."""
    return con.sql(f"""
        with s as (select d, lead(d) over (order by d) nx from (select distinct d from chains where spot is not null)),
        a as (select d, expiration, strike, type from chains where motivos = 0 and dte > 7 and {ZONE})
        select year(a.d) y, avg((b.d is null)::int) ausente, avg((b.motivos > 0)::int) marcada
        from a join s using (d) left join chains b on b.d = s.nx and b.expiration = a.expiration
             and b.strike = a.strike and b.type = a.type
        where s.nx is not null group by 1 order by 1""").df().set_index("y")


def entry_months(con: duckdb.DuckDBPyConnection, lo: int = 25, hi: int = 45) -> pd.DataFrame:
    """Meses cuya primera sesión tiene algún vencimiento a lo..hi días. Solo fechas, sin precios."""
    return con.sql(f"""
        with f as (select min(d) d from chains where spot is not null group by date_trunc('month', d)),
        x as (select f.d, bool_or(dte between {lo} and {hi}) ok from f join
              (select distinct d, dte from chains) using (d) group by 1)
        select year(d) y, count(*) meses, count(*) filter (where ok) con_vencimiento
        from x group by 1 order by 1""").df().set_index("y")


def file_fields(con: duckdb.DuckDBPyConnection, raw: Path) -> pd.DataFrame:
    """Campos del fichero que no son de fiar: `mark` lejos del medio e `in_the_money`."""
    return con.sql(f"""
        select year(d) y, avg((abs(mark - mid) > 0.011)::int) mark_mal, i.itm_true
        from chains join (select year(date) y, count(*) filter (where in_the_money) itm_true
                          from read_parquet('{raw}') group by 1) i on i.y = year(d)
        where mid is not null group by 1, 3 order by 1""").df().set_index("y")


def _pct(x: float, n: int = 1) -> str:
    return f"{100 * x:.{n}f} %".replace(".", ",")


def _int(x: float) -> str:
    return f"{int(x):,}".replace(",", ".")


def to_markdown(r: dict) -> str:
    y, nx, em, ff, days = r["por_ano"], r["dia_siguiente"], r["meses_entrada"], r["campos"], r["dias"]
    tot = y[["filas", "faltan", *REASONS, "validas"]].sum()
    L = ["# [038] Calidad de las cadenas diarias de SPY, 2008-2025", "",
         ("Generado por `scripts/e038_spy_chain_quality.py`. Umbrales en `config/options_spy.yaml`. "
         "Ninguna fila se ha borrado: cada una conserva su motivo."), "",
         "## Filas por año", "",
         "Cada fila descartada cuenta una vez, por el primer motivo que aplica en el orden de las columnas.", "",
         ("| Año | Filas | Sesiones que faltan | Sin bid | Cruzada o bloqueada | Horquilla | Cota de arbitraje | "
         "Arbitraje vertical | Válidas | Horquilla mediana |"), "|" + "---|" * 10]
    for k, v in y.iterrows():
        L.append(f"| {k} | {_int(v.filas)} | {int(v.faltan)} | {_int(v.sin_bid)} | {_int(v.cruzada_o_bloqueada)} | "
                 f"{_int(v.horquilla)} | {_int(v.arbitraje_cota)} | {_int(v.arbitraje_vertical)} | "
                 f"{_pct(v.validas / v.filas)} | {_pct(v.horquilla_mediana)} |")
    L.append(f"| **Total** | {_int(tot.filas)} | {int(tot.faltan)} | {_int(tot.sin_bid)} | "
             f"{_int(tot.cruzada_o_bloqueada)} | {_int(tot.horquilla)} | {_int(tot.arbitraje_cota)} | "
             f"{_int(tot.arbitraje_vertical)} | {_pct(tot.validas / tot.filas)} | |")
    L += ["", f"Además, {int(tot.sesion_invalida)} filas con fecha de un día sin bolsa. Sesiones que faltan: "
          + ", ".join(r["faltan"]) + ".", "",
          "## La zona que usaría el spread", "",
          ("Calls a 7-45 días con strike entre −3 % y +6 % del spot. «Al día siguiente»: contratos válidos hoy que "
          "mañana no están o están marcados. Entrada: meses cuya primera sesión tiene un vencimiento a 25-45 días, "
          "contados hasta el último día en que se puede operar."), "",
          ("| Año | Válidas | Horquilla mediana | En $ | Ausente al día siguiente | Marcada al día siguiente | "
          "Meses con entrada posible |"), "|" + "---|" * 7]
    for k, v in y.iterrows():
        L.append(f"| {k} | {_pct(v.zona_validas)} | {_pct(v.zona_horquilla)} | "
                 f"{v.zona_horquilla_usd:.2f}".replace(".", ",")
                 + f" | {_pct(nx.ausente[k], 2)} | {_pct(nx.marcada[k], 2)} | "
                 f"{em.con_vencimiento[k]} de {em.meses[k]} |")
    L += ["", "## Días marcados", "",
          ("Desajuste: el spot implícito por paridad se aparta más de 50 pb del cierre. Horquilla: mediana cerca del "
          "dinero y a 20-60 días por encima del 5 %."), "",
          "| Día | Motivo | Desajuste (pb) | Horquilla cerca del dinero |", "|---|---|---|---|"]
    names = {"no_session": "sin bolsa", "flag_gap": "desajuste", "flag_spread": "horquilla",
             "flag_repeated": "cotizaciones repetidas"}
    for v in days.itertuples():
        why = ", ".join(t for c, t in names.items() if getattr(v, c))
        gap = "—" if pd.isna(v.gap_bps) else f"{v.gap_bps:+.0f}"
        L.append(f"| {v.dia} | {why} | {gap} | {'—' if pd.isna(v.atm_spread) else _pct(v.atm_spread)} |")
    L += ["", "## Campos del fichero", "",
          "| Año | `mark` a más de 1 céntimo del medio | Filas con `in_the_money` verdadero |", "|---|---|---|"]
    L += [f"| {k} | {_pct(v.mark_mal, 2)} | {int(v.itm_true)} |" for k, v in ff.iterrows()]
    return "\n".join(L) + "\n"


def run(reports_dir: Path = REPORTS_DIR) -> dict:
    cfg = load_config()
    con = build(cfg)
    raw = DATA_DIR.parent / cfg["datos"]["carpeta"] / "SPY_options.parquet"
    r = {"por_ano": by_year(con), "faltan": missing_sessions(con), "dias": flagged_days(con),
         "dia_siguiente": next_day_gaps(con), "meses_entrada": entry_months(con), "campos": file_fields(con, raw)}
    n_raw = con.sql("select count(*) from raw").fetchall()[0][0]
    if n_raw != int(r["por_ano"]["filas"].sum()):
        raise AssertionError("se han perdido filas por el camino")
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "e038_spy_chain_quality.md").write_text(to_markdown(r), encoding="utf-8")
    js = {k: (json.loads(v.reset_index().to_json(orient="records")) if isinstance(v, pd.DataFrame) else v)
          for k, v in r.items()}
    js["config"] = {k: v for k, v in cfg.items() if k != "datos"}
    (reports_dir / "e038_spy_chain_quality.json").write_text(json.dumps(js, indent=1, ensure_ascii=False))
    return r
