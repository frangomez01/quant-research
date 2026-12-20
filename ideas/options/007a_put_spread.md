# [007a] Put spread vendido en SPY (bull put spread), mensual

**Evidencia previa: media-alta para la prima; débil para la estructura concreta con ala.**

## Hipótesis económica
Los inversores pagan de más por protección a la baja: la volatilidad implícita del S&P 500 supera
de media a la realizada posterior (VIX medio 19,3 vs vol realizada 15,1 en 1990-2018, unos
4 puntos; positiva ~86% de los días). Quien vende la put cobra esa prima de riesgo de volatilidad
(VRP) más una parte de la prima de renta variable (beta ~0,56). No es dinero gratis: es el pago
por asumir pérdidas grandes justo cuando el mercado cae y la liquidez desaparece (asimetría
negativa: skew mensual del PUT -2,1 vs -0,8 del S&P). La put larga (ala) limita esa pérdida a
cambio de devolver parte de la prima: las puts muy OTM son las más caras en términos de VRP
(Bondarenko 2014), así que el ala cuesta más de lo que "vale" y reduce el retorno esperado.

## Reglas exactas
- **Subyacente:** SPY.
- **Entrada:** tercer viernes de cada mes, 11:30-12:00 ET. Vencimiento: mensual estándar siguiente (~28-35 DTE).
- **Pata corta:** put con delta más cercana a -0,20.
- **Pata larga:** put con delta más cercana a -0,05 (mismo vencimiento). Igual que el lado put de CNDR.
- **Gestión:** ninguna intramensual (sin stop, sin toma de beneficios). Riesgo ya definido por el ala.
  Cierre el viernes de vencimiento por la mañana y nueva entrada en el mismo roll.
  Se registra en sombra (sin operarla) la variante "cerrar al 50% del crédito" solo como descriptiva; no cuenta como prueba.
- **Tamaño:** nº de spreads = floor(5% de la cuenta / (anchura − crédito) / 100).
- **Salida definitiva de la estrategia:** si en paper el coste real de ida y vuelta supera el 25% del crédito medio.

## Costes
Venta de la corta al bid, compra de la larga al ask, y lo mismo al cerrar. Comisión 0,65 USD por
contrato y pata (0,25 si la prima < 0,05, típico del ala al cerrar). Proxy: 1 pb (base) y 3 pb
(estrés) del nocional por pata y transacción.

## Riesgo de cola y drawdown según la literatura (proxy PUT: put ATM, sin ala, con colateral completo)
| Fuente | Periodo | PUT | S&P 500 TR |
|---|---|---|---|
| Ficha Cboe del PUT | 2007-2025 | 7,0% anual, vol 10,7%, MaxDD -32,7%, Sharpe 0,50 | 10,6%, 15,4%, -50,9%, 0,59 |
| Neuberger Berman (2017), gestor del producto | 1990-2017 | 9,9%, vol 9,7%, MaxDD -33% | 10,1%, 14,2%, -50% |
| Bondarenko (2019) para Cboe | 1986-2018 | vol 9,95%, beta 0,56, skew -2,09; mejor Sharpe de los índices Cboe | vol 14,93%, skew -0,81 |
| CXO Advisory (bruto) | 2006-2015 | PUT 6,6%; WPUT (semanal) 5,6% | 7,1% |

Años malos del PUT: 2008 (el grueso del -32,7%), 2018 (-5,9% vs -4,4% del S&P: pierde MÁS que el
índice en un año de picos de volatilidad), 2020 (+2,1% vs +18,4%: cae con el crash y no recupera
la rebota en V), 2022 (-7,7% vs -18,1%). Lectura honesta: con datos desde 2007 el Sharpe del
PUT es **peor** que el del S&P; la ventaja 1986-2018 depende mucho de los años 90 y 2000-2002.

## Fidelidad del proxy: **baja-media**
PUT vende ATM sin ala y con colateral completo. Nuestra regla es 20Δ/5Δ. Comparten la fuente de
retorno (VRP + beta) pero el perfil de cola es distinto: el spread pierde con más frecuencia
relativa al crédito y nunca más que la anchura. El proxy contesta "¿la prima de vender puts del
S&P compensa con costes?", no "¿cuánto gana este spread?". Esa segunda pregunta solo la contestan
cadenas reales.

## Predicción (pre-registrada)
- Primario (alpha, DSR ≥ 0,95 con N=18 e IC de ΔSharpe > 0): **NO PASA**. ΔSharpe con IC que incluye 0.
- Puerta a paper (costes estrés): **PASA**, sobre todo por MaxDD ≈ 0,6 × B&H.

## Fuentes
- [Cboe, ficha del índice PUT](https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_PUT-Index.pdf)
- [Cboe sobre Bondarenko (2019), "Historical Performance of Put-Writing Strategies"](https://www.cboe.com/insights/posts/white-paper-shows-volatility-risk-premium-facilitated-higher-risk-adjusted-returns-for-put-index)
- [Neuberger Berman (2017), "Uncovering the Equity Index PutWrite Strategy"](https://www.nb.com/documents/public/en-us/uncovering_the_equity_index_putwrite_strategy.pdf) — material comercial del gestor
- [CXO Advisory, índices PutWrite de Cboe](https://www.cxoadvisory.com/?p=28335)
- Bondarenko (2014), "Why Are Put Options So Expensive?", Quarterly Journal of Finance. Coval y Shumway (2001), "Expected Option Returns", Journal of Finance.
- [Metodología Cboe: precio VWAP 11:30-12:00, liquidación SOQ (PPUT, misma familia)](https://cdn.cboe.com/api/global/us_indices/governance/PPUT_Methodology.pdf)
