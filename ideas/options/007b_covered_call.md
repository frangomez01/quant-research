# [007b] Covered call en SPY, call 30Δ mensual

**Evidencia previa: media.** El patrón "menos volatilidad, retorno parecido" está bien
documentado; la interpretación habitual ("ingreso extra") es engañosa.

## Hipótesis económica
Se mantiene la prima de renta variable (100 acciones de SPY) y se vende la call: se cobra VRP de
la call a cambio de ceder la cola derecha. Israelov y Nielsen (2015) la descomponen en tres
piezas: (1) beta pasiva al S&P, (2) volatilidad corta (compensada por la VRP) y (3) una apuesta
de "market timing" implícita (la delta de la cartera cambia con el mercado: menos exposición
tras subidas, más tras caídas) que **no** tiene prima y solo añade riesgo. Casi todo el riesgo
de una covered call es riesgo de renta variable: el drawdown es parecido al de B&H.
Con 30Δ (BXMD) se cede menos subida que con ATM (BXM) y se conserva más prima de renta variable.

## Reglas exactas
- **Posición base:** 100 acciones de SPY por contrato.
- **Venta:** call del vencimiento mensual estándar siguiente, delta más cercana a +0,30, tercer viernes 11:30-12:00 ET.
- **Gestión:** sin cierre anticipado. **Excepción obligatoria por ser SPY americano:** si la call
  está ITM el día antes del ex-dividendo de SPY (vencimientos de mar/jun/sep/dic), se recompra
  ese día al ask para evitar asignación anticipada, y se vuelve a vender la del roll normal.
- **Roll:** recompra al ask el viernes de vencimiento por la mañana y nueva venta al bid.
- **Tamaño:** 1 unidad en paper (~60k USD de nocional). No apta para capital pequeño real tal cual.

## Costes
Call vendida al bid, recomprada al ask. Comisión 0,65 USD/contrato. Las acciones no se tocan salvo
asignación (comisión de acciones IBKR ~0,005 USD/acción). Proxy: 1 pata, 1 pb / 3 pb.

## Riesgo de cola y drawdown según la literatura (proxy BXMD)
- Black y Szado (2016) para Cboe, 1986-2015: **BXMD 10,66% anual**, el mayor de los índices de
  venta de opciones estudiados (PUT 10,13%). Cboe destaca a BXMD, PUT y CMBO como los de mejor Sharpe/Sortino.
- Beta de los índices de venta de Cboe: 0,57-0,82; BXMD está en la parte alta (más exposición).
- MaxDD: no he encontrado una cifra verificada de BXMD; se calcula en e007. Por construcción
  esperamos un drawdown cercano al de B&H en 2008 (la call no protege: solo amortigua la prima).

## Fidelidad del proxy: **alta**
BXMD vende exactamente la call 30Δ mensual del SPX al VWAP de 11:30-12:00. Diferencias:
americana/dividendos de SPY y que el índice no paga spread.

## Predicción (pre-registrada)
- Primario: **NO PASA** (ΔSharpe pequeño, IC con el 0).
- Puerta a paper: **NO PASA** por drawdown: MaxDD > 0,8 × B&H.

## Fuentes
- [Israelov y Nielsen (2015), "Covered Calls Uncovered", FAJ 71(6)](https://www.aqr.com/Insights/Research/Journal-Article/Covered-Calls-Uncovered)
- [Israelov y Nielsen (2014), "Covered Call Strategies: One Fact and Eight Myths", FAJ](https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/FAJ-Covered-Call-Strategies-One-Fact-and-Eight-Myths.pdf)
- [Cboe: estudio de Black y Szado (2016) sobre índices de venta de opciones](https://ir.cboe.com/news/news-details/2016/Study-Analyzes-Performance-of-CBOE-SP-500-SPX-Options-Selling-Indexes-02-23-2016/default.aspx)
- [Cboe: BXM, BXMD, PUT y CMBO](https://www.cboe.com/insights/posts/benchmark-indices-series-income-generation-and-smoother-returns-with-cboes-bxm-bxmd-put-and-cmbo-indices)
