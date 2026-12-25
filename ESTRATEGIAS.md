# ESTRATEGIAS

Registro de estrategias candidatas: hipótesis, reglas, estado y motivo. Incluye las descartadas. El detalle estadístico de cada prueba está en [`RESEARCH_LOG.md`](RESEARCH_LOG.md) con el mismo ID.

Estados: **pendiente** (sin programar) · **en ajuste** · **a la espera de aprobación** · **descartada** · **dudosa** · **pasa a paper trading**.

## Resumen

| # | Estrategia | ID | Estado | Variantes probadas | Motivo |
|---|---|---|---|---|---|
| 1 | IBS con tendencia (SPY y QQQ) | [037a] | **dudosa** | 9 | Gana al azar (percentil 97 en 2016-2026), pero no demuestra ventaja sobre SPY y en 2024-2026 no se distingue del azar (percentil 38). No va a paper |
| 2 | Volatilidad objetivo (SPY) | [037b] | **descartada** | 9 | En la validación solo ganan a su control 4 de 8 parámetros vecinos (se exigían 5). Reduce la caída, no mejora el Sharpe de forma fiable |
| 1+2 | Cartera 80 % candidata 2 + 20 % candidata 1 | [037c] | **descartada** | 1 | Depende de la 2, que está descartada |
| 3 | Divergencia SMT SPY/QQQ en mínimos de 20 días | — | pendiente | 0 | Sin programar |
| 4 | Compras de 2 o más directivos en 30 días (Form 4) | — | pendiente | 0 | Sin programar |
| 5 | Candidata 1 ejecutada con put credit spreads | — | pendiente | 0 | Sin programar. La 1 quedó dudosa: no hay base para añadirle costes de opciones |
| 6 | Bull call spread mensual en SPY | [038] | **descartada** | 1 | En 2008-2018, Sharpe 0,05 frente a 0,43 de SPY a la misma delta media. Los costes se llevan el 90 % del bruto. 2019-2025 sin abrir |
| 7 | Put credit spread mensual en SPY | [040] | **descartada** | 1 | En 2008-2018, Sharpe 0,30 frente a 0,43 de SPY a la misma delta media, y peores caídas a igual volatilidad. Cumple 1 de 5 condiciones. 2019-2025 sin abrir |

Variantes de la tanda [037]: 19; de [038]: 1; de [040]: 1. Total del proyecto: 126. Tablas: [ajuste, hasta 2015](reports/e037_ajuste.md), [validación 2016-2023](reports/e037_validacion_2016_2023.md) y [validación completa, 2016-2026](reports/e037_validacion_completa.md).

## 1. IBS con tendencia [037a]
- **Hipótesis:** en un mercado alcista, un cierre cerca del mínimo del día refleja venta forzada o con prisa (rebalanceo de ETF, coberturas). Quien compra aporta liquidez y cobra la reversión de los días siguientes. Pierde quien tiene que vender hoy.
- **Reglas:** IBS = (cierre − mínimo) / (máximo − mínimo); si máximo = mínimo no hay señal. Entrada: IBS < 0,20 y cierre > SMA200. Salida: IBS > 0,80 o 5 sesiones en posición. 50 % del capital por activo, solo largos, señal al cierre de t y ejecución en la apertura de t+1.
- **Control:** 1.000 simulaciones de entradas al azar en días con cierre > SMA200, con el mismo número de operaciones y las mismas duraciones.

## 2. Volatilidad objetivo [037b]
- **Hipótesis:** la volatilidad es persistente y el retorno esperado no sube en proporción cuando sube la volatilidad. Reducir exposición cuando es alta mejora el retorno por unidad de riesgo (Moreira y Muir, 2017).
- **Reglas:** SPY con peso = min(1, 12 % / volatilidad anualizada de 20 días). Solo se reajusta si el peso cambia más de 10 puntos. Resto en letras a 3 meses.
- **Control:** SPY con peso fijo igual a la exposición media.

## 1+2. Cartera conjunta [037c]
80 % candidata 2 + 20 % candidata 1. Pesos fijados de antemano, sin optimizar.

## 6. Bull call spread en SPY [038]
- **Hipótesis:** la call vendida financia parte de la volatilidad implícita, que de media está cara.
- **Reglas:** el primer día del mes, compra la call en el dinero y vende la de +3 %, a unos 35 días. Sale al 50 % del beneficio máximo o a 7 días. Riesgo del 2 % por operación.
- **Control:** SPY con la misma delta media y el resto en letras.
- **Informe:** [regla base, 2008-2018](reports/e038_backtest_desarrollo.md).

## 7. Put credit spread en SPY [040]
- **Hipótesis:** quien compra puts paga una prima por protegerse; quien las vende la cobra a cambio de perder en las caídas.
- **Reglas:** a 35 días del vencimiento mensual, vende la put de delta −0,20 y compra la de −0,05. Sale a 7 días. Riesgo del 2 % por operación. [Ficha](ideas/options/040_put_credit_spread.md).
- **Control:** SPY con la misma delta media y el resto en letras.
- **Informe:** [desarrollo, 2008-2018](reports/e040_desarrollo.md).

## Pendientes (sin programar)
- **3. Divergencia SMT SPY/QQQ en mínimos de 20 días.** Antecedente: la SMT intradía en NQ/ES se descartó en [033].
- **4. Compras de 2 o más directivos en 30 días (Form 4).** Antecedente: las compras oportunistas de insiders no pasaron en [032], porque el spread se comía la ventaja.
- **5. Candidata 1 ejecutada con put credit spreads.** Antecedente: 0 de 5 estrategias con opciones pasaron en [007].

## Pruebas anteriores de la misma familia
Cuentan en el total de pruebas del proyecto y contaminan parte de la validación (se vieron datos hasta 2023):
- [004] 4a y [015] 015b: volatilidad objetivo en SPY y en el mercado de EE. UU. desde 1926. No pasaron.
- [019a]: IBS en SPY y QQQ. No demuestra ventaja.
- [035]: IBS en QQQ con señal a las 15:45 y ejecución al cierre. No pasó.
