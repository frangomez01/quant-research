# Cola de ideas para replicar (búsqueda en GitHub y Substack, 2026-12-20)

Cada idea entra por `TEMPLATE.md` con pre-registro. Antes de nada se descartan las que repiten algo ya probado
(SMA200/momentum absoluto [014d]/[015a]/[016d], turn-of-month [009], dual momentum [010], RSI+Bollinger [012], IBS [016a]).

Criterios para ordenar: (1) hipótesis económica con literatura revisada; (2) datos a nuestro alcance (Yahoo diario,
IBKR intradía, Dukascopy); (3) que no sea la misma apuesta que algo ya probado; (4) señales de alarma en la fuente.

| Prioridad | Idea | Fuente | Hipótesis / literatura | Datos | Comentario |
|---|---|---|---|---|---|
| 1 | **Momentum intradía del mercado**: el retorno desde el cierre anterior hasta las 10:00 predice el de la última media hora (SPY) | Gao, Han, Li y Zhou (2018, JFE); Baltussen, Da, Lammers y Martens (2021, JFE) | Cobertura gamma de dealers y rebalanceo de ETF apalancados al cierre; más fuerte en días de volatilidad alta | Barras de 30 min de IBKR (SPY desde ~2005) | Misma familia que lo que sugiere el IBS ([016a]): flujos de fin de sesión en EE. UU. Operable con MOC. |
| 2 | **Deriva nocturna**: largo SPY/ES solo de cierre a apertura | Lou, Polk y Skouras (2019, JFE); Boyarchenko, Larsen y Whelan (2023, RFS) | Casi todo el retorno de la renta variable de EE. UU. llega de noche; relacionado con el inventario de los dealers | Yahoo diario (apertura y cierre) | Dos operaciones al día: los costes deciden. Comparar con futuros ES (2 pb). |
| 3 | **Deriva previa al FOMC**: largo las 24 h antes del comunicado | Lucca y Moench (2015, JF) | Prima por riesgo de la decisión; publicaciones posteriores dicen que se debilitó tras 2015 | Yahoo diario + calendario FOMC | Pocas observaciones (8 al año). Buena prueba de "desaparece tras publicarse". |
| 4 | Reversión tras hueco bajista en SPY: comprar si abre por debajo del mínimo anterior, vender en el primer día verde | [setup4alpha](https://setup4alpha.substack.com/p/the-simplest-gap-down-reversal-trading) | Reversión diaria (como IBS) | Yahoo diario | El propio autor dice que rinde menos que B&H. Correlacionada con IBS: sirve de control, no de idea nueva. |
| 5 | Comprar debilidad en componentes del Nasdaq 100 (RSI(3) < 10, límite 1% bajo el mínimo, salida +1,75%) | [backtest.substack](https://backtest.substack.com/p/buying-weakness-on-the-nasdaq-100) | Reversión de corto plazo en acciones volátiles | Necesita composición histórica sin sesgo de supervivencia (no gratis) | Bien documentada, con fuera de muestra 2007-2015. Bloqueada por los datos. |
| 6 | Reversión cruzada noche → día en futuros de índices y ETF sectoriales | [quantreturns](https://quantreturns.substack.com/p/overnight-mean-reversion) | Ineficiencias de precio de los ETF (Petajisto) | Precios de apertura fiables (Yahoo no sirve para futuros) | **Alarma:** Sharpe de 4 a 7 y señal y ejecución en el mismo precio de apertura (look-ahead que señala un lector). Ejemplo de lo que la plantilla debe cazar. |

Repositorios útiles encontrados:
- [mayherprog/registered-backtests](https://github.com/mayherprog/registered-backtests): replicación pre-registrada de 12 estrategias publicadas (GEM, GTAA, RSI-2, IBS, turn-of-month, VAA…). Conclusión: nada sobrevive al comparar con B&H a igual exposición. Coincide con [016].
- [paperswithbacktest/awesome-systematic-trading](https://github.com/paperswithbacktest/awesome-systematic-trading): catálogo de estrategias de papers con reglas; buena fuente de fichas.
- [matimacazaga/strategist](https://github.com/matimacazaga/strategist): implementación de "151 Trading Strategies" (Kakushadze y Serur).
- Descarga de Dukascopy: [keyhankamyar/TickVault](https://github.com/keyhankamyar/TickVault), [terukusu/download-tick-from-dukascopy](https://github.com/terukusu/download-tick-from-dukascopy) (para 016c).

Propuesta: después de 016b y 016c, pre-registrar 1 y 2 juntas como [017] (flujos de fin de sesión y nocturnos en EE. UU.),
con el IBS de [016a] como referencia y sin reutilizar parámetros vistos.
