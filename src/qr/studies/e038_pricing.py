"""[038] Fase 2: error y coste de los métodos, IV recalculada y error de la aproximación europea.

No calcula resultados de ninguna estrategia. Requiere `scripts/e038_spy_chain_quality.py` antes.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR
from qr.options.chains import implied_forward
from qr.options.iv import iv_deamericanized, iv_european
from qr.options.pricing import binomial_price, bs_greeks, bs_price, fd_price, mc_price
from qr.options.spy_eod import ROOT, load_config
from qr.options.spy_iv import build_iv, call_one_dividend

REPORTS_DIR = DATA_DIR.parent / "reports"
# call de 35 días al 3 % fuera de dinero, como la pata vendida del spread
CASE = {"S": 100.0, "K": 103.0, "T": 35 / 365, "r": 0.03, "sigma": 0.18, "q": 0.015}
ZONE = "c.type = 'call' and c.dte between 7 and 45 and c.strike / c.spot between 0.97 and 1.06"


def _time(f, reps: int) -> float:
    """Mediana de milisegundos por llamada."""
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        f()
        ts.append(time.perf_counter() - t)
    return 1e3 * float(np.median(ts))


def method_comparison() -> pd.DataFrame:
    """Error absoluto frente a Black-Scholes y tiempo por precio. En Montecarlo, un error estándar."""
    exact = bs_price(**CASE)
    rows = [("Black-Scholes", "fórmula", 0.0, _time(lambda: bs_price(**CASE), 200))]
    for n in (50, 100, 200, 400, 800):
        kw = {**CASE, "scheme": "cn", "n_x": n, "n_t": n // 2, "rannacher": 2}
        rows.append(("Crank-Nicolson", f"{n}×{n // 2}", abs(fd_price(**kw).price - exact),
                     _time(lambda kw=kw: fd_price(**kw), 7)))
    for m in (10_000, 100_000, 1_000_000):
        for anti in (False, True):
            se = mc_price(**CASE, n_paths=m, antithetic=anti, seed=38)[1]
            rows.append(("Montecarlo" + (" con antitéticas" if anti else ""), f"{m:,}".replace(",", "."),
                         se,
                         _time(lambda m=m, a=anti: mc_price(**CASE, n_paths=m, antithetic=a, seed=0), 5)))
    return pd.DataFrame(rows, columns=["metodo", "tamano", "error", "ms"])


def connect(folder: Path, raw: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set memory_limit = '8GB'")
    con.execute(f"create view chains as select * from read_parquet('{folder}/chains/*/*.parquet')")
    con.execute(f"create view iv as select * from read_parquet('{folder}/iv/*.parquet')")
    for t in ("und", "days", "fwd"):
        con.execute(f"create view {t} as select * from read_parquet('{folder}/{t}.parquet')")
    con.execute(f"create view raw as select * from read_parquet('{raw}')")
    return con


def coverage(con) -> pd.DataFrame:
    """Qué parte de las filas válidas tiene IV y por qué falta en el resto."""
    return con.sql("""
        with a as (select year(c.d) y, count(*) validas, count(*) filter (where c.dte = 0) vence_hoy,
                          count(*) filter (where c.dte > 0 and f.d is null) sin_forward
                   from chains c left join fwd f using (d, expiration) where motivos = 0 group by 1),
        b as (select year(d) y, count(iv) con_iv, count(*) - count(iv) fuera_de_cotas,
                     avg((iv is null)::int) filter (where type = 'call' and dte between 7 and 45
                                                    and strike / spot between 0.97 and 1.06) zona_sin_iv
              from iv group by 1)
        select * from a join b using (y) order by y""").df().set_index("y")


def versus_file(con) -> pd.DataFrame:
    """IV recalculada menos la del fichero, de 7 a 120 días y a ±10 % del spot; y salto call-put en el dinero."""
    a = con.sql("""
        select year(iv.d) y, median(100 * abs(iv.iv - c.file_iv)) dif_mediana,
               avg((abs(iv.iv - c.file_iv) > 0.02)::int) mas_de_2, avg((c.file_iv > 1.5 * iv.iv)::int) muy_alta,
               median(abs(iv.delta - c.file_delta)) dif_delta
        from iv join chains c using (d, expiration, type, strike)
        where iv.iv is not null and iv.dte between 7 and 120 and abs(iv.strike / iv.spot - 1) < 0.1
        group by 1""").df().set_index("y")
    b = con.sql("""
        select year(a.d) y, median(100 * abs(a.iv - b.iv)) salto_propio, median(100 * abs(ca.file_iv - cb.file_iv)) salto_fichero
        from iv a join iv b using (d, expiration, strike)
        join chains ca on ca.d = a.d and ca.expiration = a.expiration and ca.strike = a.strike and ca.type = 'call'
        join chains cb on cb.d = a.d and cb.expiration = a.expiration and cb.strike = a.strike and cb.type = 'put'
        where a.type = 'call' and b.type = 'put' and a.dte between 20 and 60 and abs(a.strike / a.forward - 1) < 0.02
        group by 1""").df().set_index("y")
    return a.join(b).sort_index()


def atm_iv_30(con) -> pd.Series:
    """IV en el dinero (strike más cercano al forward) interpolada a 30 días en varianza total."""
    x = con.sql("""
        with a as (select d, expiration, dte, iv, row_number() over (partition by d, expiration
                          order by abs(strike / forward - 1), type) n
                   from iv where iv is not null and dte between 7 and 90)
        select d, dte, iv from a where n = 1 order by d, dte""").df()
    out = {}
    for d, g in x.groupby("d"):
        if g["dte"].min() <= 30 <= g["dte"].max():
            out[pd.Timestamp(d)] = np.sqrt(np.interp(30, g["dte"], g["iv"] ** 2 * g["dte"]) / 30)
    return pd.Series(out, name="atm30")


def versus_vix(con, vix: pd.Series) -> dict:
    j = pd.concat([atm_iv_30(con) * 100, vix.rename("vix")], axis=1, join="inner").dropna()
    dif = j["vix"] - j["atm30"]
    return {"dias": len(j), "correlacion": float(j.corr().iloc[0, 1]),
            "correlacion_cambios": float(j.diff().corr().iloc[0, 1]),
            "vix_menos_atm_por_ano": dif.groupby(dif.index.year).median().round(2).to_dict()}


def call_exercise_error(con, per_year: int = 3000) -> pd.DataFrame:
    """Prima de ejercicio anticipado de las calls de la zona, con el dividendo discreto pagado de verdad."""
    df = con.sql(f"""
        with s as (select *, row_number() over (partition by year(d) order by hash(d, expiration, strike)) n
                   from iv c where {ZONE} and iv is not null)
        select s.*, u.d ex, u.div from s left join und u on u.div > 0 and u.d > s.d
               and u.d <= s.d + s.dte where n <= {per_year}""").df()
    df["eep"] = 0.0
    m = df["div"].notna().to_numpy()
    x = df[m]
    t = (pd.to_datetime(x["ex"]) - pd.to_datetime(x["d"])).dt.days / 365
    eu, am = call_one_dividend(x["spot"], x["strike"], x["dte"] / 365, x["r"], x["iv"], x["div"], t)
    df.loc[m, "eep"] = am - eu
    df["puntos_iv"] = 100 * df["eep"] / df["vega"]
    df["lado"] = np.where(df["strike"] < df["spot"], "dentro (hasta -3 %)", "fuera (hasta +6 %)")
    df["dividendo"] = np.where(m, "con dividendo", "sin dividendo")
    g = df.groupby(["lado", "dividendo"])
    return pd.DataFrame({"filas": g.size(), "eep_mediana_usd": g["eep"].median(), "eep_p95_usd": g["eep"].quantile(0.95),
                         "eep_max_usd": g["eep"].max(), "iv_p95_puntos": g["puntos_iv"].quantile(0.95)}).reset_index()


def dividend_iv_error() -> pd.DataFrame:
    """Error de IV del método completo cuando hay un dividendo antes de vencer, con σ conocida.

    Se fabrican calls americanas y puts con un dividendo discreto (S = 400, D = 1,5, 35 días), se estima el
    forward por paridad con ellas, como con los datos reales, y se invierte Black-Scholes. La put se toma
    europea: antes de un dividendo no compensa ejercerla y el resto de su prima se mide aparte.
    """
    S, D, r, n = 400.0, 1.5, 0.03, 35
    T, K = n / 365, S * np.array([0.97, 0.98, 0.99, 1.0, 1.01, 1.02, 1.03, 1.06])
    rows = []
    for sig in (0.12, 0.20, 0.35):
        for days in (5, 20, 34, 35):
            t = days / 365
            eu, am = call_one_dividend(S, K, T, r, sig, D, t)
            put = eu - (S - D * np.exp(-r * t)) + K * np.exp(-r * T)
            fwd = float(np.median((K + (am - put) * np.exp(r * T))[:-1]))
            q = r - np.log(fwd / S) / T
            true_fwd = S * np.exp(r * T) - D * np.exp(r * (T - t))
            for kind, px in (("call", am), ("put", put)):
                iv = iv_european(px, S, K, T, r, q, kind)
                rows += [{"sigma": sig, "dias_a_ex": days, "tipo": kind, "k": k / S - 1, "error_iv": 100 * (v - sig),
                          "eep_usd": float(a - e), "sesgo_forward_pb": 1e4 * (fwd / true_fwd - 1)}
                         for k, v, a, e in zip(K, iv, am, eu, strict=True)]
    return pd.DataFrame(rows)


def ex_date_expirations(con) -> pd.DataFrame:
    """¿Se ve en los datos? Spot implícito de los vencimientos que caen en la fecha ex-dividendo menos el del
    resto de vencimientos del mismo día, en fracción del dividendo. Con opciones europeas sería 0."""
    return con.sql("""
        with f as (select fwd.*, u.div, u.div is not null es_ex from fwd left join und u on u.d = last_trade and u.div > 0
                   where dte between 15 and 60),
        g as (select d, median(spot_implied) filter (where es_ex) a, median(spot_implied) filter (where not es_ex) b,
                     max(div) div from f group by d)
        select count(*) dias, median((a - b) / div) fraccion_mediana, quantile_cont((a - b) / div, 0.25) p25,
               quantile_cont((a - b) / div, 0.75) p75 from g where a is not null and b is not null""").df()


def _forward_bias(g: pd.DataFrame) -> dict:
    r = float(g["r"].iloc[0])
    f = implied_forward(g, r, float(g["q"].iloc[0]), band=0.03)
    return {"y": pd.Timestamp(g["d"].iloc[0]).year, "dte": int(g["dte"].iloc[0]), "r": r,
            "sesgo_pb": 1e4 * (g["forward"].iloc[0] / f["F"] - 1), "sigma": float(g["iv"].median())}


def _put_error(row: tuple) -> float:
    price, S, K, T, r, q, iv = row
    return 100 * (iv - iv_deamericanized(price, S, K, T, r, q, "put", 100, 50)[0])


def put_exercise_error(con, exps_per_year: int = 8, puts_per_year: int = 80) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sesgo del forward por usar puts americanas en la paridad, y de la IV de las puts vendibles."""
    x = con.sql(f"""
        with s as (select d, expiration, row_number() over (partition by year(d) order by hash(d, expiration)) n
                   from fwd where dte between 25 and 45)
        select iv.*, c.bid, c.ask, upper(iv.type[1]) "right", iv.dte / 365.0 "T" from s join iv using (d, expiration)
        join chains c using (d, expiration, type, strike)
        where n <= {exps_per_year} and abs(iv.strike / iv.spot - 1) <= 0.03""").df()
    p = con.sql(f"""
        with s as (select iv.*, c.mid, row_number() over (partition by year(d) order by hash(d, expiration, strike)) n
                   from iv join chains c using (d, expiration, type, strike)
                   where iv.type = 'put' and iv.dte between 25 and 45 and iv.strike / iv.spot between 0.92 and 1.0
                         and iv.iv is not null)
        select mid, spot, strike, dte / 365.0 "T", r, q, iv, year(d) y from s where n <= {puts_per_year}""").df()
    with ProcessPoolExecutor(4) as ex:
        fb = pd.DataFrame(ex.map(_forward_bias, [g for _, g in x.groupby(["d", "expiration"])]))
        p["error_iv"] = list(ex.map(_put_error, p.drop(columns="y").itertuples(index=False, name=None), chunksize=40))
    fb["iv_call"] = _iv_shift(fb)
    return fb, p


def _iv_shift(fb: pd.DataFrame) -> np.ndarray:
    """Puntos de IV que mueve en una call en el dinero un error del forward de `sesgo_pb`."""
    T = fb["dte"].to_numpy() / 365
    g = bs_greeks(100.0, 100.0, T, 0.0, fb["sigma"].to_numpy(), 0.0, "call")
    return -100 * g["delta"] * (fb["sesgo_pb"].to_numpy() / 100) / g["vega"]


def _table(df: pd.DataFrame, head: list[str], fmt: list[str]) -> list[str]:
    body = ["| " + " | ".join(f.format(v).replace(".", ",") if f else str(v) for f, v in zip(fmt, row, strict=True)) + " |"
            for row in df.itertuples(index=False, name=None)]
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *body, ""]


def to_markdown(r: dict) -> str:
    c = r["cobertura"].drop(columns="zona_sin_iv").reset_index()
    c["pct"] = 100 * c["con_iv"] / c["validas"]
    f = r["fichero"].reset_index()
    f["mas_de_2"] *= 100
    d = r["dividendo_simulado"]
    d = d[(d["tipo"] == "call") & d["k"].round(2).isin([0.0, 0.03])]
    d = d.assign(k=(100 * d["k"]).round())[["sigma", "dias_a_ex", "k", "error_iv", "sesgo_forward_pb", "eep_usd"]]
    fw, pu, vx, ex = r["forward"], r["puts_error_iv"], r["vix"], r["vencen_en_ex"].iloc[0]
    L = ["# [038] Fase 2: valoración de las cadenas de SPY", "", "Generado por `scripts/e038_pricing.py`.", "",
         "## Error y coste por método", "",
         ("Call a 35 días, 3 % fuera de dinero, S = 100. Error frente a la fórmula de Black-Scholes; en Montecarlo, "
          "un error estándar."), ""]
    L += _table(r["metodos"], ["Método", "Malla o caminos", "Error ($)", "ms por precio"], ["", "", "{:.6f}", "{:.3f}"])
    L += ["## Cobertura de la IV recalculada", "",
          "Sin forward: más de 400 días o menos de 3 pares call-put. Fuera de cotas: valor temporal nulo o negativo.", ""]
    L += _table(c, ["Año", "Válidas", "Vencen ese día", "Sin forward", "Con IV", "Fuera de cotas", "% con IV"],
                ["{:.0f}"] * 6 + ["{:.1f}"])
    L += ["## Frente a la IV del fichero", "",
          ("Opciones a 7-120 días y ±10 % del spot. El salto compara la IV de la call y de la put del mismo strike, en "
           "el dinero: debería ser casi 0."), ""]
    L += _table(f[["y", "dif_mediana", "mas_de_2", "dif_delta", "salto_propio", "salto_fichero"]],
                ["Año", "Diferencia mediana (puntos)", "% a más de 2 puntos", "Diferencia mediana de delta",
                 "Salto call-put propio", "Salto call-put del fichero"],
                ["{:.0f}", "{:.2f}", "{:.0f}", "{:.3f}", "{:.2f}", "{:.2f}"])
    L += ["## Frente al VIX", "",
          (f"IV en el dinero a 30 días: correlación {vx['correlacion']:.3f} en niveles y {vx['correlacion_cambios']:.3f} "
           f"en cambios diarios ({vx['dias']} días). El VIX queda por encima todos los años porque incluye el skew."), "",
          "## Error de tratar SPY como europea", "",
          (f"- Forward por paridad, por las puts americanas ({fw['vencimientos']} vencimientos a 25-45 días): percentil "
           f"95 de {fw['sesgo_pb']['p95']:.1f} pb, que mueven {fw['iv_call']['p95']:.2f} puntos la IV de una call."),
          (f"- IV de puts a 25-45 días y hasta 8 % fuera de dinero ({pu['puts']}): percentil 95 de {pu['p95']:.2f} "
           f"puntos, máximo {pu['max']:.2f}."),
          (f"- Vencimientos que caen en la fecha ex-dividendo ({ex['dias']:.0f} días): el spot implícito queda por "
           f"encima del resto en {ex['fraccion_mediana']:.2f} dividendos de mediana. Con opciones europeas sería 0."), "",
          "Prima de ejercicio anticipado de las calls de la zona (7-45 días, −3 % a +6 %):", ""]
    L += _table(r["calls"].iloc[:, :6], ["Lado", "Antes de vencer", "Filas", "Mediana ($)", "Percentil 95 ($)", "Máximo ($)"],
                ["", "", "{:.0f}", "{:.2f}", "{:.2f}", "{:.2f}"])
    L += ["Error de IV del método completo con σ conocida (simulado: S = 400, dividendo de 1,5 $, 35 días):", ""]
    L += _table(d, ["σ", "Días hasta el dividendo", "Strike frente al spot (%)", "Error de IV (puntos)",
                    "Sesgo del forward (pb)", "Prima de ejercicio ($)"],
                ["{:.2f}", "{:.0f}", "{:+.0f}", "{:+.2f}", "{:.1f}", "{:.2f}"])
    return "\n".join(L)


def run(vix: pd.Series, rebuild: bool = False, reports_dir: Path = REPORTS_DIR) -> dict:
    cfg = load_config()
    folder, raw = ROOT / cfg["datos"]["salida"], ROOT / cfg["datos"]["carpeta"] / "SPY_options.parquet"
    t = time.perf_counter()
    todo = [y for y in range(2008, 2026) if rebuild or not (folder / "iv" / f"{y}.parquet").exists()]
    build_iv(folder, todo)
    seconds = time.perf_counter() - t if todo else None
    con = connect(folder, raw)
    n = con.sql("select count(*) from iv").fetchall()[0][0]
    fb, puts = put_exercise_error(con)
    q = lambda s: {"mediana": float(s.median()), "p95": float(s.abs().quantile(0.95)), "max": float(s.abs().max())}
    hi = fb["r"] > 0.02
    r = {"metodos": method_comparison(), "iv_segundos": seconds, "iv_filas": n, "cobertura": coverage(con),
         "fichero": versus_file(con), "vix": versus_vix(con, vix), "calls": call_exercise_error(con),
         "dividendo_simulado": dividend_iv_error(), "vencen_en_ex": ex_date_expirations(con),
         "forward": {"vencimientos": len(fb), "sesgo_pb": q(fb["sesgo_pb"]), "iv_call": q(fb["iv_call"]),
                     "sesgo_pb_r_alto": q(fb.loc[hi, "sesgo_pb"]), "sesgo_pb_r_bajo": q(fb.loc[~hi, "sesgo_pb"])},
         "puts_error_iv": {"puts": len(puts), **q(puts["error_iv"].dropna())},
         "americana": {"call_cn_americana_menos_europea_caso_base": _american_case()}}
    js = {k: (json.loads(v.reset_index().to_json(orient="records")) if isinstance(v, pd.DataFrame) else v)
          for k, v in r.items()}
    (reports_dir / "e038_pricing.json").write_text(json.dumps(js, indent=1, ensure_ascii=False))
    (reports_dir / "e038_pricing.md").write_text(to_markdown(r), encoding="utf-8")
    return r


def _american_case() -> dict:
    kw = {**CASE, "n_x": 400, "n_t": 200, "rannacher": 2}
    return {"cn": fd_price(**kw, american=True).price - bs_price(**CASE),
            "binomial": binomial_price(**CASE, n=4000, american=True) - bs_price(**CASE)}
