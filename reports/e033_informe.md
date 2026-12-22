# [033] ICT "bias + SMT + IFVG" en NQ, velas de 1 minuto

## Veredicto: descartada

En el 80% de desarrollo (6 sep 2012 a 14 feb 2024, 2.854 sesiones) la estrategia hace 298 operaciones y pierde **0,25 R netos por operación** (IC 95%: −0,40 a −0,10). Pierde antes de costes, pierde en las 30 variantes y queda en el percentil 0,5 de las entradas al azar. Buy & hold tuvo Sharpe +0,89 en el mismo periodo; la estrategia, −0,97.

El holdout no se ha abierto y fran ha decidido dejarlo sellado (2026-12-22): basta un criterio para descartarla, así que no podía cambiar el veredicto.

| Criterio fijado de antemano | Resultado | ¿Descarta? |
|---|---|---|
| El IC 95% de la expectativa neta incluye 0 | No llega a incluirlo: todo el IC es negativo, que es peor | Sí |
| No supera el percentil 95 del control aleatorio | −0,25 frente a +0,07 (media del azar: −0,06) | Sí |
| Un año aporta más de la mitad del beneficio | No hay beneficio que repartir | No aplica |
| Negativa en el holdout | Sin abrir | – |

## Qué aporta cada pieza

| Variante | Operaciones | Acierto | R bruta | R neta | IC 95% de R neta | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|
| A completa | 298 | 29% | −0,16 | −0,25 | [−0,40, −0,10] | −0,97 | −39% |
| B sin SMT | 1669 | 31% | −0,10 | −0,20 | [−0,27, −0,13] | −1,77 | −162% |
| C sin IFVG (a mercado) | 990 | 33% | −0,03 | −0,38 | [−0,48, −0,27] | −2,14 | −192% |
| D sin bias | 554 | 30% | −0,13 | −0,22 | [−0,34, −0,11] | −1,17 | −64% |
| A con costes x2 | 298 | 29% | −0,16 | −0,34 | [−0,49, −0,18] | −1,27 | −52% |
| A, cota optimista | 298 | 30% | −0,15 | −0,24 | [−0,39, −0,09] | −0,93 | −38% |

- **Ninguna pieza rescata a las demás.** Quitar la SMT, el IFVG o el bias no da una versión rentable.
- **La SMT sola no predice nada:** entrando a mercado tras ella (C), el resultado bruto es −0,03 R, indistinguible de 0. Con stops de unos 7 puntos, los costes son 0,35 R.
- **Esperar al IFVG con una orden límite no mejora el bruto.** Encaja con la selección adversa de las órdenes límite, que se ejecutan justo cuando el precio vuelve en contra. Es una interpretación, no algo que se haya medido.
- **No es una señal para operar al revés.** En paseos aleatorios sintéticos el mismo motor da −0,07 R brutos (error ±0,04), y el IC del bruto real (−0,31 a −0,01) lo incluye. Es compatible con no tener información.
- MaxDD sobre 100.000 $ con 500 $ de riesgo fijo y sin reinvertir; por eso B y C superan el 100%.

## Sensibilidad completa (pivote · FVG en ATR · objetivo)

| Parámetros | Operaciones | Acierto | R bruta | R neta | IC 95% de R neta | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|
| 3 · 0 · 1,5R | 503 | 33% | −0,20 | −0,30 | [−0,41, −0,19] | −1,54 | −74% |
| 3 · 0 · 2R | 503 | 29% | −0,19 | −0,29 | [−0,41, −0,16] | −1,35 | −72% |
| 3 · 0 · 3R | 503 | 25% | −0,12 | −0,22 | [−0,36, −0,08] | −0,89 | −62% |
| 3 · 0,25 · 1,5R | 404 | 33% | −0,19 | −0,28 | [−0,39, −0,17] | −1,41 | −56% |
| 3 · 0,25 · 2R | 404 | 28% | −0,18 | −0,27 | [−0,40, −0,14] | −1,22 | −55% |
| 3 · 0,25 · 3R | 404 | 26% | −0,12 | −0,21 | [−0,36, −0,06] | −0,80 | −46% |
| 3 · 0,5 · 1,5R | 265 | 30% | −0,26 | −0,34 | [−0,48, −0,20] | −1,43 | −46% |
| 3 · 0,5 · 2R | 265 | 28% | −0,21 | −0,29 | [−0,45, −0,14] | −1,10 | −40% |
| 3 · 0,5 · 3R | 265 | 24% | −0,19 | −0,27 | [−0,45, −0,09] | −0,89 | −39% |
| 5 · 0 · 1,5R | 367 | 35% | −0,15 | −0,25 | [−0,38, −0,12] | −1,07 | −46% |
| 5 · 0 · 2R | 367 | 32% | −0,11 | −0,21 | [−0,36, −0,06] | −0,82 | −41% |
| 5 · 0 · 3R | 367 | 27% | −0,08 | −0,17 | [−0,34, +0,00] | −0,57 | −40% |
| 5 · 0,25 · 1,5R | 298 | 32% | −0,20 | −0,29 | [−0,42, −0,16] | −1,26 | −44% |
| 5 · 0,25 · 2R **(base)** | 298 | 29% | −0,16 | −0,25 | [−0,40, −0,10] | −0,97 | −39% |
| 5 · 0,25 · 3R | 298 | 25% | −0,16 | −0,25 | [−0,42, −0,07] | −0,83 | −38% |
| 5 · 0,5 · 1,5R | 198 | 30% | −0,25 | −0,33 | [−0,48, −0,17] | −1,21 | −34% |
| 5 · 0,5 · 2R | 198 | 28% | −0,20 | −0,28 | [−0,45, −0,10] | −0,92 | −30% |
| 5 · 0,5 · 3R | 198 | 22% | −0,28 | −0,36 | [−0,55, −0,16] | −1,08 | −36% |
| 8 · 0 · 1,5R | 248 | 33% | −0,22 | −0,30 | [−0,47, −0,14] | −1,04 | −39% |
| 8 · 0 · 2R | 248 | 27% | −0,26 | −0,35 | [−0,53, −0,17] | −1,11 | −43% |
| 8 · 0 · 3R | 248 | 24% | −0,18 | −0,27 | [−0,47, −0,05] | −0,72 | −37% |
| 8 · 0,25 · 1,5R | 205 | 31% | −0,23 | −0,31 | [−0,47, −0,15] | −1,11 | −32% |
| 8 · 0,25 · 2R | 205 | 27% | −0,24 | −0,32 | [−0,49, −0,15] | −1,04 | −33% |
| 8 · 0,25 · 3R | 205 | 22% | −0,23 | −0,31 | [−0,52, −0,11] | −0,87 | −32% |
| 8 · 0,5 · 1,5R | 135 | 29% | −0,28 | −0,36 | [−0,55, −0,17] | −1,09 | −24% |
| 8 · 0,5 · 2R | 135 | 26% | −0,26 | −0,33 | [−0,54, −0,11] | −0,91 | −23% |
| 8 · 0,5 · 3R | 135 | 21% | −0,27 | −0,35 | [−0,58, −0,09] | −0,82 | −23% |

Las 27 son negativas, en bruto y en neto. Solo una tiene un IC que toca el 0 (+0,004), lo esperable al mirar 27. Deflated Sharpe de la base: 6·10⁻⁸ con 30 pruebas y 4·10⁻⁹ con 102.

## Resultado por año (base, R netos)

| Año | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Operaciones | 3 | 17 | 23 | 21 | 24 | 23 | 34 | 20 | 28 | 35 | 31 | 35 | 4 |
| R | −4,0 | −6,4 | −8,1 | −7,3 | −5,1 | −11,1 | −10,5 | +0,5 | −7,9 | −2,2 | −10,2 | −4,1 | +1,9 |

## Fiabilidad y límites

- **Datos:** CFD de IBKR a precio medio, no futuros. En las 519 sesiones comunes, el 38% de las entradas del CFD no existe en los futuros. La conclusión es sobre la idea en el índice, no sobre la cuenta exacta de un operador de MNQ.
- **Mechas erróneas en 2013:** hay 192 velas de NQ con mechas de al menos 10 veces el rango de su entorno, 187 de ellas en 2013. La revisión de calidad de la fase 0 no las detectó. Sin 2013, la media sigue en −0,24 R.
- **Velas de 1 minuto:** resolver a favor todas las ambigüedades dentro de la vela solo cambia una operación (−0,24 R).
- **Reglas:** el enunciado dejaba 18 ambigüedades, resueltas por escrito antes de ver datos. Otro operador ICT podría definirlas de otra forma; probarlas ahora sería buscar hasta encontrar.
- **Costes:** 0,624 $ por contrato y lado y 1 tick en salidas a mercado: 0,09 R de media.

Reglas y diseño: `RESEARCH_LOG.md`, entrada [033]. Código: `src/qr/strategies/ict_smt_ifvg.py`, `src/qr/studies/e033_ict.py`. Los precios y los gráficos de operaciones no se publican por la licencia de los datos.
