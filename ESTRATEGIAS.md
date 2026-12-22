# ESTRATEGIAS

Registro de estrategias candidatas: hipótesis, reglas, estado y motivo. Incluye las descartadas. El detalle estadístico de cada prueba está en [`RESEARCH_LOG.md`](RESEARCH_LOG.md) con el mismo ID.

Estados: **pendiente** (sin programar) · **en ajuste** · **a la espera de aprobación** · **descartada** · **dudosa** · **pasa a paper trading**.

## Resumen

| # | Estrategia | ID | Estado | Variantes probadas | Motivo |
|---|---|---|---|---|---|
| 1 | IBS con tendencia (SPY y QQQ) | [037a] | a la espera de aprobación | 9 | Sobrevive al ajuste: percentil 98,1 del azar. Mismo Sharpe que SPY (0,41) |
| 2 | Volatilidad objetivo (SPY) | [037b] | a la espera de aprobación | 9 | Sobrevive al ajuste por poco: Sharpe 0,45 frente a 0,40 de su control, no significativo |
| 1+2 | Cartera 80 % candidata 2 + 20 % candidata 1 | [037c] | a la espera de aprobación | 1 | Sharpe 0,47 frente a 0,41 de SPY en el ajuste, no significativo |
| 3 | Divergencia SMT SPY/QQQ en mínimos de 20 días | — | pendiente | 0 | Sin programar |
| 4 | Compras de 2 o más directivos en 30 días (Form 4) | — | pendiente | 0 | Sin programar |
| 5 | Candidata 1 ejecutada con put credit spreads | — | pendiente | 0 | Sin programar; depende de que la 1 sobreviva |

Variantes de esta tanda: 19. Total del proyecto: 124. Resultados del ajuste (hasta 2015): [`reports/e037_ajuste.md`](reports/e037_ajuste.md). La validación (2016 en adelante) no se ha abierto.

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

## Pendientes (sin programar)
- **3. Divergencia SMT SPY/QQQ en mínimos de 20 días.** Antecedente: la SMT intradía en NQ/ES se descartó en [033].
- **4. Compras de 2 o más directivos en 30 días (Form 4).** Antecedente: las compras oportunistas de insiders no pasaron en [032], porque el spread se comía la ventaja.
- **5. Candidata 1 ejecutada con put credit spreads.** Antecedente: 0 de 5 estrategias con opciones pasaron en [007].

## Pruebas anteriores de la misma familia
Cuentan en el total de pruebas del proyecto y contaminan parte de la validación (se vieron datos hasta 2023):
- [004] 4a y [015] 015b: volatilidad objetivo en SPY y en el mercado de EE. UU. desde 1926. No pasaron.
- [019a]: IBS en SPY y QQQ. No demuestra ventaja.
- [035]: IBS en QQQ con señal a las 15:45 y ejecución al cierre. No pasó.
