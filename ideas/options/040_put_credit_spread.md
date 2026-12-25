# [040] Put credit spread en SPY con cadenas reales: hipótesis y reglas

**Estado: DESCARTADA el 2026-12-25 (cumple 1 de 5 condiciones en 2008-2018).** Reglas aprobadas por fran el 2026-12-25, antes de calcular ningún resultado. Pre-registro y resultado en el RESEARCH_LOG [040].

## Qué se quiere saber

Si vender un put spread mensual en SPY gana más que tener SPY con la misma exposición, pagando horquilla y comisiones. Es [007a] con cadenas reales en lugar del índice PUT de Cboe.

## Hipótesis económica

- **Quién paga y por qué.** Fondos y particulares compran puts para protegerse. Quien las vende pierde justo cuando cae la bolsa y falta liquidez, y pide una prima por ello. En [026], el VIX superó a la volatilidad posterior en 4,1 puntos de media y en el 85 % de los meses (1990-2023).
- **Qué parte es ventaja.** El spread vendido también tiene delta positiva: gana cuando sube la bolsa. Eso ya lo da SPY. Solo cuenta lo que quede después de restar esa exposición.
- **Qué cuesta el riesgo definido.** La put comprada, más lejana, es la más cara en volatilidad: en 2008-2018, 24 % de mediana frente al 19 % de la vendida. Limita la pérdida y devuelve parte de la prima.

### En contra

- [007a]: el índice PUT quedó por debajo de SPY en 2007-2023 (Sharpe 0,43 frente a 0,58).
- Dew-Becker y Giglio (2025) encuentran que en los últimos 15 años el alfa de las opciones sobre índices no se distingue de cero. La prima puede haber desaparecido.
- 4,1 puntos es la prima medida con el VIX, no la de este spread. La de aquí será menor.

## Reglas

| | Regla | Motivo |
|---|---|---|
| Subyacente | SPY, vencimiento mensual (tercer viernes) | El más líquido, y existe todos los meses desde 2008 |
| Señal | Cierre de la sesión más cercana a 35 días del vencimiento | En vez del primer día del mes: con aquella regla faltaban 31 de 60 meses en 2008-2012, justo los años de crisis |
| Pata vendida | Put con delta más cercana a −0,20 | Fijada en [007a] |
| Pata comprada | Put con delta más cercana a −0,05, mismo vencimiento | Fijada en [007a] |
| Ejecución | Sesión siguiente: vende al bid, compra al ask | Igual que [038] |
| Salida | Primera sesión a 7 días o menos del vencimiento | Evita la última semana y casi toda la asignación. Libera el sitio para el mes siguiente |
| Toma de beneficios y stop | No hay | Sin evidencia previa que los justifique. La pérdida ya está limitada |
| Filtro de entrada | No hay | El de VIX de [007e] no se adoptó |
| Tamaño | Pérdida máxima (ancho − crédito + comisiones) ≤ 2 % del capital | Igual que [038] |
| Capital del backtest | 1.000.000 $ | El de la cuenta paper. Con 100.000 $ sale 1 contrato por mes y el redondeo mandaría |

**Costes:** los de [038]: 0,65 $ por contrato y pata, mínimo de 1 $ por orden y tasas. La liquidez cobra DGS3MO. Se informa también a precio medio, solo para medir la horquilla.

### Casos especiales

1. **La put comprada no tiene bid al salir.** Se da por vendida a 0 $, sin comisión. El motor de [038] esperaría a que hubiera bid y retrasaría la salida: hay que corregirlo, con test.
2. **Asignación anticipada.** Si la put vendida está dentro de dinero y su valor temporal es menor que el interés del strike hasta el vencimiento, se cierra en la sesión siguiente. El motor solo lo trata en calls: hay que añadirlo.
3. **Falta una cotización.** Se usa la siguiente sesión en que estén las dos patas y se registra. Tras 5 sesiones sin poder entrar, se salta el mes.
4. **Crédito nulo o negativo al ejecutar.** No se opera y se registra.
5. **Días anómalos.** No se excluye ninguno.

## Lo que ya se sabe de la entrada

Medido solo con cotizaciones de entrada de 2008-2018 (131 meses de 132; enero de 2008 no tiene entrada posible). No se ha mirado cómo acaba ninguna operación.

| Mediana | Delta 0,20 / 0,05 (propuesta) | Delta 0,20 / 0,10 (alternativa) |
|---|---|---|
| Distancia del strike vendido | 4,8 % bajo el spot | 4,8 % |
| Ancho | 7,0 % del spot | 3,5 % |
| Crédito sobre el ancho | 6 % | 8,5 % |
| Pérdida máxima por cada dólar de crédito | 15,7 $ | 10,8 $ |
| Costes de ida y vuelta sobre el crédito (*) | 9 % | 14 % |
| Riesgo por contrato con SPY a 727 $ (cotizaciones del 18-dic-2026) | 4.800-5.400 $ | 2.100-2.300 $ |
| Cuenta mínima para un contrato al 2 % | 240.000-270.000 $ | 105.000-115.000 $ |

(*) Supone que salir cuesta lo mismo en dólares que entrar.

- **Costes:** equivalen a unos 0,8 puntos de volatilidad. Es lo primero que tiene que superar la prima.
- **Cuenta pequeña:** la versión propuesta no cabe en una cuenta de menos de unos 240.000 $ con el 2 % de riesgo. Un "sí" valdría para paper, no para empezar con poco dinero.

## Periodos

| Tramo | Fechas | Cuándo se abre |
|---|---|---|
| Desarrollo | 2008-2018 | Al aprobar estas reglas |
| Validación | 2019-2021 | Solo si pasa el desarrollo |
| Prueba final | 2022-2025 | Solo cuando fran lo pida. Una vez |

**Contaminación:** 2019-2021 y 2022-2023 no son del todo limpios. [007] y [026] ya vieron esos años con índices, y se sabe qué hizo SPY. Existen backtests públicos de put spreads en SPY que cubren parte de 2018-2025; no se han abierto para no contaminar la prueba final.

## Criterio, fijado antes de ver resultados

**Referencias:** (a) SPY con la delta media de la estrategia más liquidez; (b) SPY con su delta de cada día más liquidez, que aísla la prima; (c) SPY con dividendos; (d) solo liquidez.

**1. Pasa el desarrollo** si, con costes, cumple las cinco:
- Sharpe mayor que el de (a).
- Retorno medio por encima de (b).
- Media del 5 % de peores meses no peor que la de (a) a igual volatilidad. Vender seguros mejora el Sharpe a costa de la cola, y el Sharpe no lo ve.
- Sharpe mayor que 0 en el último tercio de las sesiones (obligatorio desde el 2026-12-25).
- Con una caída simulada de SPY del 20 % en una sesión, su Sharpe sigue por encima del de (a) con la misma caída (obligatorio al vender opciones desde el 2026-12-25).

Si falla una, se descarta y no se abre 2019-2021.

**2. Pasa la validación** si cumple las cinco también en 2019-2021 y, en 2008-2021 completo, el IC95 % del exceso sobre (b) queda por encima de 0 (bootstrap por bloques) y el DSR es ≥ 0,95 con todas las pruebas del proyecto.

**3. Va a paper** solo si además aguanta la prueba final.

**Número de pruebas:** 1 (el proyecto pasa de 125 a 126 si nadie añade otra antes). La rejilla solo se ejecuta si pasa el desarrollo: delta vendida 0,15 / 0,20 / 0,30 × salida a 7 días / al 50 % del crédito o a 7 días / a vencimiento. Son 8 pruebas más, se enseña entera y no sirve para cambiar la regla.

## Qué puede detectar la prueba

Con precios simulados (sin datos históricos), el resultado de cada operación, descontada la exposición a SPY, varía un 9-12 % del riesgo. Con 131 operaciones el error estándar es de 0,8-1 % del riesgo.

- Si la prima fuera de 4 puntos: un 3,1 % bruto y un 2,5 % neto. Se vería.
- Si fuera de 2 puntos: un 1,6 % bruto y un 1 % neto. No se distinguiría de cero.

Es decir: la prueba puede descartar una prima grande, no demostrar una pequeña. Es una aproximación: las crisis reales tienen colas más gordas que el modelo.

## Predicción

- Más del 80 % de aciertos y pérdidas mucho mayores que las ganancias.
- Sharpe por debajo de (a). **No pasa el desarrollo.**
- Si me equivoco, lo primero será buscar el error: el tratamiento de la put sin bid y los meses de otoño de 2008.

## Trabajo si se aprueba

1. Motor: entrada por vencimiento mensual, put sin bid y asignación de puts, con tests. No cambia ningún resultado de [038].
2. Pre-registro en el RESEARCH_LOG y configuración en `config/put_credit_spread.yaml`, con 2019-2025 bloqueado.
3. Backtest 2008-2018, informe con las referencias y parada para que fran lo vea.

## Fuentes

- [Dew-Becker y Giglio (2025), The Decline of the Variance Risk Premium](https://ideas.repec.org/p/fip/fedhwp/101806.html) (leído el resumen, no el artículo).
- [Santa-Clara y Saretto (2004), Option Strategies: Good Deals and Margin Calls](https://escholarship.org/content/qt0499w44p/qt0499w44p_noSplash_a53c67820225e4ebff79454eb60c5447.pdf): con opciones del S&P 500 de 1985-2002, los costes y las llamadas de margen reducen mucho lo que gana quien vende puts.
- Internas: [007], [026] y [038] del RESEARCH_LOG.
