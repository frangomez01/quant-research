# RESEARCH_LOG

Una entrada por experimento o decisión. Se escribe ANTES de ver resultados la parte de hipótesis y criterio de éxito (pre-registro); después, resultado y conclusión. No se borran entradas fallidas: cuentan como pruebas para el DSR.

**Contador global de pruebas (N):** 124 tras [037] (105 con las entradas [024]-[036] de los PR 5-11, aún sin fusionar, y 19 de [037]). En esta rama: 47 hasta [023] (13 hasta [005], 5 de opciones en [007], 5 de ETFs en [009]-[012], 2 selectores en [013], 8 de la rama agresiva en [014], 2 en [015], 3 en [017], 1 en [018], 4 en [019] del hilo de replicación (PR 4), 1 en [020], 1 en [021], 1 en [022], 1 en [023])
**Holdout sellado:** desde 2024-01-01. No usado.
**Numeración de fases:** las entradas [001]-[005] usan el roadmap v1 (`docs/ROADMAP_v1.md`); desde [006], el roadmap v2 (`ROADMAP.md`). Los IDs de entrada son estables y coinciden con el código: `[NNN]` ↔ `src/qr/studies/eNNN_*.py` ↔ `scripts/eNNN_*.py` ↔ `reports/eNNN_*`. Las fichas de la fábrica (`ideas/NNN_*.yaml`) comparten la misma numeración.

---

## Plantilla

### [ID] Título corto — YYYY-MM-DD
- **Fase:** 
- **Hipótesis económica:** por qué debería existir el efecto (quién pierde dinero al otro lado, qué riesgo se cobra, qué fricción/comportamiento lo explica).
- **Predicción falsable:** qué métrica, en qué datos, con qué umbral. Ej.: "Sharpe OOS neto de costes > Sharpe B&H + 0.2 y maxDD < 0.7·maxDD B&H".
- **Diseño:**
  - Universo y periodo (IS / OOS / walk-forward):
  - Parámetros y cuántas variantes se prueban (suman a N):
  - Costes (comisión, spread, slippage):
  - Benchmark: buy & hold del mismo universo
- **Resultado:** tabla IS vs OOS vs B&H (Sharpe, maxDD, CAGR, turnover, exposición), PSR/DSR, IC bootstrap. Enlace a `experiments/<run_id>/`.
- **Conclusión:** ¿se rechaza la hipótesis? ¿Qué aprendí? ¿Señales de overfitting (IS >> OOS, sensibilidad alta a params)?
- **Siguiente paso:**

---

## Entradas

### [000] Arranque desde cero — 2026-12-08
- **Fase:** 0
- **Decisión:** no se reutiliza el pipeline anterior. Se reimplementa con motor propio y tests para que cada pieza esté verificada.
- **Lo que sabemos del trabajo previo (no validado en este repo):** SMA+ADX mejoraba Sharpe en Dow, no en cripto; selector de régimen ADX+pendiente SMA50 mejoraba OOS en Dow y empeoraba en cripto; nada batía a B&H. Se tratarán como hipótesis a re-testear en fase 4, no como hechos.
- **Siguiente paso:** fase 1 (datos) tras OK.

### [001] Fase 1: datos y benchmark buy & hold — 2026-12-08
- **Fase:** 1 (infraestructura, no cuenta como prueba de estrategia: N no cambia)
- **Qué se hizo:** `qr.data` (descarga Yahoo, checks de calidad, parquet, holdout sellado ≥ 2024-01-01, alineación de calendario cripto/bolsa), `qr.backtest.metrics` y `benchmarks` (B&H por activo y EW mensual). 13 tests sobre datos sintéticos.
- **Resultado (ejecutado en local, hash datos processed `1ca18917002c`):**
  - 11 tickers, 59.145 filas pre-holdout, 8.443 en holdout (sellado). 0 errores, 4 avisos de retorno extremo, todos reales: EEM/EFA 2008-10-13 y EEM 2008-10-28 (rebotes de la crisis), QQQ 2001-01-03 (bajada sorpresa de tipos de la Fed). No se corrige nada.
  - Periodo común ETFs: 2006-02-07 → 2023-12-29 (17,9 años, limitado por DBC). rf = 0.

  | | CAGR | Vol | Sharpe | MaxDD |
  |---|---|---|---|---|
  | SPY | 9,8% | 19,7% | 0,57 | -55% |
  | QQQ | 14,7% | 22,1% | 0,73 | -53% |
  | IEF | 3,4% | 7,0% | 0,51 | -24% |
  | DBC | 0,3% | 19,6% | 0,11 | -76% |
  | EW mensual (10 ETFs) | 6,8% | 13,9% | 0,54 | -41% |
  | BTC-USD (2014-09 → 2023-12, 365 d/año) | 62,8% | 70,7% | 1,05 | -83% |

- **Conclusión:**
  - Error estándar del Sharpe con 17,9 años ≈ 0,24: SPY (0,57), EW (0,54) e IEF (0,51) son estadísticamente indistinguibles. Ni siquiera QQQ vs SPY es concluyente.
  - Sharpe con rf=0 está inflado, sobre todo en activos de baja vol (IEF: con rf≈1,2% medio baja a ~0,3). Fase 2 debe usar exceso sobre T-bill.
  - QQQ y BTC están en el universo por ser ganadores conocidos ex-post: sesgo de selección del universo. Sus números no son evidencia de nada.
  - La diversificación ingenua (EW) da el Sharpe de SPY con 14 puntos menos de drawdown. **Este es el listón para estrategias multi-activo: Sharpe 0,54 / MaxDD -41% (antes de restar rf).** Para estrategias de un solo activo, el B&H de ese activo.
- **Siguiente paso:** fase 2, motor de backtest con ejecución t+1, costes y tipo libre de riesgo.

### [002] Fase 2: motor de backtest — 2026-12-08
- **Fase:** 2 (infraestructura, N no cambia)
- **Qué se hizo:** `qr.backtest.engine.run_backtest`: señal con cierre t, ejecución al cierre t+1, pesos que derivan entre rebalanceos, caja a rf (^IRX), costes |Δw|·bps por clase de activo (`costs.py`, 3-7 bps ETFs, 25 bps cripto). `checks.assert_no_lookahead` por truncamiento. Sharpe en exceso sobre rf. Interfaz de estrategia `precios -> pesos` con `buy_and_hold` y `periodic_rebalance`.
- **Verificación:** 24 tests. Señal que mira el futuro da Sharpe > 5 con delay=0 y el test de truncamiento la detecta; señales aleatorias Sharpe ≈ 0; caja rinde rf; coste = bps × turnover.
- **Decisión de diseño:** el rebalanceo periódico se señala el primer día del periodo, no el último: "último día del mes" requiere saber que mañana cambia el mes y el test de truncamiento lo marca como look-ahead.
- **Resultado (hash datos `f7a2c41d9810`, 2006-02 → 2023-12, rf medio 1,29%, ejecución t+1):**

  | | CAGR | Vol | Sharpe exc. | MaxDD | Turnover/año | Coste/año |
  |---|---|---|---|---|---|---|
  | SPY B&H | 9,8% | 19,7% | 0,51 | -55% | 0,06* | 0,00% |
  | EW sin rebalanceo | 7,4% | 13,7% | 0,49 | -38% | 0,06* | 0,00% |
  | EW mensual | 7,0% | 13,9% | 0,47 | -40% | 0,41 | 0,02% |
  | EW trimestral | 7,2% | 13,7% | 0,48 | -40% | 0,27 | 0,01% |
  | EW diario | 7,3% | 14,2% | 0,48 | -39% | 1,78 | 0,08% |
  | EW diario, costes x3 | 7,2% | 14,2% | 0,47 | -39% | 1,78 | 0,24% |

  \* = solo la compra inicial (1,0 / 17,9 años). No es un error.
- **Conclusión:**
  - Coherencia con fase 1: usar exceso sobre rf resta ≈ rf/vol al Sharpe (SPY 0,57 → 0,51; EW 0,54 → 0,47). Cuadra.
  - Con turnover < 2x/año los costes son irrelevantes (≤ 8 bps/año, 24 bps con costes x3). Los costes empezarán a importar en estrategias con turnover > 10x/año: ahí es donde hay que mirarlos.
  - La frecuencia de rebalanceo no cambia nada material: todas las variantes EW están en 0,47-0,49, muy por debajo del error estándar (≈ 0,24). Que "sin rebalanceo" salga mejor es casualidad de la muestra (deja correr a QQQ/SPY), no una regla.
  - **Benchmarks fijados para la fase 4:** activo único → su B&H (SPY: Sharpe 0,51, MaxDD -55%). Multi-activo → EW mensual (Sharpe 0,47, MaxDD -40%).
  - Limitaciones del motor: costes lineales (sin impacto de mercado; válido para tamaños de particular), sin impuestos, sin préstamo de títulos en cortos.
- **Siguiente paso:** fase 3, validación estadística.

### [003] Fase 3: validación estadística — 2026-12-08
- **Fase:** 3 (infraestructura, N no cambia: solo se valida a los benchmarks)
- **Qué se hizo:** `qr.validation`: error estándar del Sharpe (Mertens), PSR, DSR y MinTRL; bootstrap estacionario (IC del Sharpe, ΔSharpe pareado vs benchmark, distribución del MaxDD); IS/OOS y walk-forward (rolling/anchored) con reoptimización por fold; nula de timing aleatorio; `validate()` con veredicto (DSR ≥ 0,95 y IC de ΔSharpe vs benchmark > 0).
- **Verificación (35 tests):** de 1000 estrategias sin edge, PSR>0,95 en ~5%; la mejor de las 1000 tiene PSR>0,99 y Sharpe anual >0,8, pero DSR<0,95; un edge real (Sharpe 1,2, 15 años) pasa DSR con N=20; E[max Sharpe] teórico coincide con simulación; el walk-forward solo ve datos hasta train_end al elegir parámetros.
- **Lección:** la nula de una estrategia long/flat no es Sharpe 0: es el Sharpe de entrar y salir al azar del mismo activo, que hereda su deriva. Hay que batir esa distribución, no el cero.
- **Resultado con datos reales (2006-02 → 2023-12, 4505 días):**
  - SPY B&H: Sharpe 0,51, IC95% [0,11, 0,94], PSR 0,984, MinTRL 10,5 años. MaxDD histórico -55%; bootstrap mediana -40%, rango 95% [-64%, -25%].
  - EW mensual − SPY: ΔSharpe -0,04, IC95% [-0,23, +0,12].
  - Nula timing aleatorio long/flat sobre SPY (hold 5/20/60 d): p50 ≈ 0,37, p95 ≈ 0,62-0,66, p99 ≈ 0,72-0,76.
  - Umbral DSR (Sharpe anual por azar): N=10 → 0,37; N=100 → 0,60; N=1000 → 0,77.
- **Conclusión:**
  - Ni la prima de renta variable, el efecto más estudiado que existe, es concluyente con 18 años: IC [0,11, 0,94]. Cualquier estrategia con Sharpe ~0,5 necesita >10 años de OOS para distinguirse de cero.
  - El -55% de 2008 está en la cola mala del bootstrap. Un MaxDD de backtest es una sola realización: planificar para el percentil malo (-64%), no para el histórico.
  - La comparación pareada es mucho más potente que comparar IC sueltos (±0,18 frente a ±0,4) porque la estrategia y el benchmark están correlacionados. Aun así, para batir a SPY de forma demostrable hace falta un ΔSharpe sostenido de ≳ +0,2.
  - **Listón para timing long/flat sobre SPY: Sharpe > 0,62** (p95 de entrar/salir al azar) **y > SPY B&H 0,51 con IC pareado > 0.** Un Sharpe de 0,6 en una estrategia de timing no es evidencia de nada. Esto explica por qué SMA/ADX "mejoraban" el Sharpe en el Dow sin que hubiera señal demostrable.
  - Probar 100 variantes regala Sharpe 0,60 por azar: las parrillas de parámetros de la fase 4 tienen que ser pequeñas y fijadas de antemano.
- **Siguiente paso:** fase 4, baselines con hipótesis y parrillas pre-registradas.

### [004] Fase 4: baselines — PRE-REGISTRO — 2026-12-08
Escrito y commiteado ANTES de ejecutar con datos reales. N de esta entrada = 12 (4 + 4 + 4). El DSR de cada familia se calcula con N = 12 global.
Común: ejecución t+1, costes `costs.py`, rf ^IRX, walk-forward rolling train 5 años / test 1 año, selección por Sharpe IS. Solo cuenta la serie OOS concatenada. Criterio PASA: DSR ≥ 0,95 (N=12) **y** IC95% de ΔSharpe pareado vs benchmark > 0 en el mismo periodo OOS. Criterio secundario (no basta para PASA): MaxDD OOS ≤ 0,7 × MaxDD benchmark.

**4a. Vol targeting en SPY** (Moreira & Muir 2017)
- Hipótesis: la volatilidad es persistente y el retorno esperado no sube proporcionalmente cuando sube la vol; reducir exposición en vol alta mejora retorno/riesgo. Riesgo de la hipótesis: tras crisis, la vol alta coincide con rebotes fuertes que te pierdes.
- Regla: peso = min(max_lev, 0,15 / vol realizada anualizada), rebalanceo semanal (señal el primer día de cada semana).
- Parrilla: lookback ∈ {20, 60} días × max_lev ∈ {1,0, 1,5} → 4. Datos SPY desde 1993.
- Benchmark: SPY B&H. Predicción: ΔSharpe > 0 pero IC incluye 0; MaxDD claramente menor.

**4b. Time-series momentum multi-activo** (Moskowitz, Ooi & Pedersen 2012)
- Hipótesis: infrarreacción a la información y flujos de cobertura generan tendencias de 3-12 meses en clases de activo.
- Regla: long/flat por activo si el retorno total de `lookback` meses > 0; señal el primer día de cada mes. Pesos 1/N o inverse-vol (vol 60 días) normalizados a suma 1 entre los 10 ETFs; lo no asignado en caja a rf.
- Parrilla: lookback ∈ {6, 12} meses × pesos ∈ {1/N, inverse-vol} → 4. Datos 10 ETFs desde 2006.
- Benchmark: EW mensual de los 10 ETFs. Predicción: MaxDD claramente menor; ΔSharpe incierto.

**4c. SMA y SMA+ADX en SPY** (re-test del trabajo previo)
- Hipótesis: las tendencias del índice persisten; el filtro ADX evita operar en rangos.
- Regla: long si SMA rápida > SMA lenta (y, con ADX, ADX(14) > 20), si no caja.
- Parrilla: (20, 50), (50, 200), (20, 50)+ADX, (50, 200)+ADX → 4. Datos SPY desde 1993.
- Benchmark: SPY B&H y nula de timing aleatorio (fase 3: p95 ≈ 0,62). Predicción: NO PASA.

### [004] Fase 4: baselines — RESULTADO — 2026-12-08
| | OOS | Sharpe | Bench | ΔSharpe [IC95%] | DSR (N=12) | MaxDD | Bench DD | CAGR / bench | Turnover |
|---|---|---|---|---|---|---|---|---|---|
| 4a Vol target SPY | 1998-2023 | 0,44 | 0,40 | +0,03 [-0,10, +0,17] | 0,71 | -44% | -55% | 8% / 8% | 2,4 |
| 4b TSMOM 10 ETFs | 2011-2023 | 0,43 | 0,54 | -0,11 [-0,43, +0,24] | 0,45 | -17% | -23% | 4% / 7% | 2,3 |
| 4c SMA/ADX SPY | 1998-2023 | 0,44 | 0,40 | +0,03 [-0,26, +0,35] | 0,71 | -26% | -55% | 6% / 8% | 5,9 |

**Veredicto: 0 de 3 PASAN**, como predecía el pre-registro.
- **4a:** las 4 combinaciones fijas dan Sharpe 0,44-0,46: el resultado no depende de los parámetros (bien, no hay sobreajuste), pero tampoco hay edge en Sharpe. Reduce el DD (ratio 0,80; no llega al 0,7 del criterio secundario). El walk-forward cambia de parámetros sin patrón (4 combinaciones elegidas): es ruido entre opciones equivalentes.
- **4b:** el walk-forward pierde contra EW. La combinación canónica de la literatura (12m, inverse-vol) dio Sharpe 0,53 ≈ EW con DD -14% vs -23%, y fue la más elegida (8/13 folds), pero elegirla ahora a posteriori sería data snooping. Limitación importante: el OOS empieza en 2011 y no incluye 2008, el episodio donde el trend following históricamente aporta más. Con datos desde 2006 no se puede evitar.
- **4c:** p-valor 0,137 frente a timing aleatorio: indistinguible de entrar y salir al azar. Reduce el DD a la mitad (ratio 0,47) estando invertido el 52% del tiempo. El filtro ADX añade +0,02 (50/200) y +0,08 (20/50) de Sharpe: ruido. **No se reproduce que SMA+ADX mejore el Sharpe.**
- **Patrón común:** las tres reducen drawdown sin mejorar el Sharpe de forma demostrable. Son herramientas de gestión de riesgo, no fuentes de alpha. La reducción de DD tampoco está probada con rigor: en el OOS solo hay 2-3 mercados bajistas independientes (2000-02, 2008, 2020/2022).
- **Conclusión de fondo:** en ETFs líquidos y frecuencia diaria, las reglas técnicas clásicas no dan edge verificable. Seguir afinándolas (más filtros, más parámetros) sería un camino sin salida que solo produce overfitting.

### [005] Fase 5: cartera defensiva — PRE-REGISTRO — 2026-12-08
Escrito y commiteado antes de programar y ejecutar. **1 sola configuración, sin parrilla → N = 13.**
- **Contaminación declarada:** el diseño usa lo aprendido en la fase 4 (2011-2023): TSMOM 12m e inverse-vol / vol targeting reducen DD. Es también la especificación canónica de la literatura, pero el resultado en 2011-2023 no es independiente. El tramo 2007-2010 (incluye 2008) no se había visto con TSMOM.
- **Hipótesis:** combinar diversificación (10 ETFs), filtro de tendencia por activo (salir de lo que cae 12 meses) y control de volatilidad a nivel cartera reduce el drawdown sin perder Sharpe, porque las pérdidas grandes llegan en tendencias bajistas persistentes y con vol alta.
- **Regla:** el primer día de cada mes: peso base 1/10 por ETF si su retorno total a 12 meses > 0, si no 0. Se escala toda la cartera por min(1, 10% / vol anual estimada de la cartera con la covarianza de 60 días). Resto en caja a rf. Sin apalancamiento.
- **Periodo:** desde que hay 12 meses de historia (≈ 2007-02) hasta 2023-12. No hay parámetros que ajustar, así que no hay walk-forward.
- **Benchmark:** EW mensual de los 10 ETFs, mismo periodo.
- **Criterios:** primario (alpha) igual que fase 4: DSR ≥ 0,95 con N=13 y IC de ΔSharpe > 0. Secundario (perfil de riesgo): MaxDD ≤ 0,6 × benchmark **y** IC95% bootstrap pareado de ΔMaxDD por encima de 0 (menos DD de forma demostrable). Además se reporta el VaR mensual 95%, la métrica de riesgo de Darwinex.
- **Predicción:** primario NO PASA (ΔSharpe con IC que incluye 0). Secundario PASA.

### [005] Fase 5: cartera defensiva — RESULTADO — 2026-12-08
| 2007-03 → 2023-12 | Defensiva | EW mensual |
|---|---|---|
| CAGR | 5,0% | 6,6% |
| Vol | 7,9% | 14,1% |
| Sharpe exc. | 0,52 | 0,45 |
| MaxDD | -17,4% | -40,1% |
| Calmar | 0,28 | 0,16 |
| VaR mensual 95% | 2,7% | 5,1% |
| Exposición media | 0,63 | 1,00 |

- ΔSharpe +0,07 [-0,27, +0,44], DSR 0,66 → **primario NO PASA**. ΔMaxDD bootstrap +14,5% [+3,1%, +36,7%], ratio 0,43 → **secundario PASA**. Las dos predicciones del pre-registro se cumplen.
- **Por año:** gana claramente en los años de caída (2008: -0,4% vs -23,1%; 2022: -3,3% vs -16,4%; 2015) y pierde mucho en los rebotes en V (2009: 3,7% vs 24,9%; 2020: 2,8% vs 16,4%; 2019, 2023): sale tras la caída y vuelve tarde. Es el perfil típico del trend following: un seguro contra bajistas largas que se paga en recuperaciones rápidas.
- **Cautelas:** el diseño está contaminado para 2011-2023 (fase 4). El tramo limpio es 2007-2010 y ahí está 2008, donde más aporta: un único episodio. Con ~3 mercados bajistas en la muestra, la evidencia de reducción de DD es real (IC > 0) pero frágil.
- **Conclusión:** no es alpha; es un perfil de riesgo. Mismo Sharpe que EW con menos de la mitad de drawdown y VaR. Candidata a holdout (fase 7) como producto de bajo riesgo (p. ej. DARWIN, donde se reescala el riesgo y cuenta el retorno por unidad de riesgo y la estabilidad), no como fuente de edge.
- **Siguiente paso:** fase 6, fábrica de estrategias para buscar edge fuera de las reglas técnicas.

### [006] Reorientación: opciones + posicionamiento, reorganización del repo — 2026-12-20
- **Fase:** decisión (sin prueba; N no cambia, sigue en 13).
- **Contexto:** nuevas instrucciones del proyecto: mantener el pipeline y añadir dos módulos, opciones (pricing, griegas, IV, VRP) y posicionamiento (COT, 13F como variables de régimen y filtros). Nuevo roadmap de fases 0-7.
- **Cambios de estructura:**
  - `ROADMAP.md` pasa a v2; el v1 se archiva en `docs/ROADMAP_v1.md`.
  - `src/qr/pipeline/phaseN.py` → `src/qr/studies/eNNN_<nombre>.py`, y los scripts y salidas de `reports/` igual. Motivo: "fase 4" significaba baselines en v1 y significa VRP en v2; el ID de entrada del log no cambia nunca.
  - Nuevos paquetes vacíos con su contrato: `qr.options`, `qr.positioning` (regla de fechas de publicación escrita en el docstring).
  - Se elimina `configs/` (vacío; las configuraciones viven en las fichas de `ideas/`).
- **Discrepancia a tener en cuenta:** las instrucciones describen como "estado actual" el pipeline anterior (SMA+ADX y selector en Dow/cripto, RSI+Bollinger, momentum XS). Este repo empezó de cero ([000]) y solo contiene SMA/SMA+ADX ([004]). La fase 0 incluye por tanto portar y reevaluar RSI+Bollinger, momentum XS y el selector, con pre-registro.
- **Siguiente paso:** fase 0, tarea 1: informe estándar por estrategia (`qr.reports`).

### [007] Opciones con riesgo definido: 5 fichas y backtest proxy con índices Cboe — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de descargar los índices y de ejecutar nada. **5 configuraciones, sin parrilla → N = 13 + 5 = 18.**
- **Fase:** adelanta parte de la fase 4 (VRP) a petición de fran, en paralelo a la fase 0. Fichas en `ideas/options/`; código en `qr.data.cboe` y `qr.studies.e007_options_proxy`.
- **Contaminación declarada:** las reglas copian índices Cboe cuyo histórico ya está publicado y comentado (PUT, BXMD, CNDR, CLL). No es un test fuera de muestra de una idea nueva: es medir, con nuestros costes y nuestro benchmark, algo que la literatura ya vio. El holdout 2024+ sigue sellado y es lo único limpio.
- **Hipótesis común:** la volatilidad implícita del S&P 500 supera de media a la realizada (VRP ≈ 4 puntos, 1990-2018). Vender opciones con riesgo definido cobra esa prima a cambio de cola izquierda.
- **Fichas y proxies:**
  | id | Regla (SPY, roll el 3er viernes, vencimiento mensual siguiente) | Proxy | Patas/mes | Nocional SPX/índice |
  |---|---|---|---|---|
  | 007a | Put spread vendido, corta -0,20Δ, larga -0,05Δ | PUT (ATM sin ala: proxy imperfecto) | 1 | 1 |
  | 007b | Covered call 30Δ | BXMD | 1 | 1 |
  | 007c | Iron condor 20Δ/5Δ | CNDR (precio a mid, 10× pérdida máx. en T-bills) | 4 | 1,7 |
  | 007d | Collar put 95% trimestral + call 110% mensual | CLL | 1 (+1 trimestral) | 1 |
  | 007e | 007a solo si VIX/100 > vol realizada SPY 21d al cierre previo al roll | PUT + VIX | 1 | 1 |
- **Diseño:** índices Cboe diarios → retornos con costes → mensuales (fin de mes), desde que hay SPY (1993-02) hasta 2023-12. Benchmark: SPY buy & hold, retorno total, mismos meses. Sin parámetros ajustados: no hay walk-forward; todo el periodo es evaluación.
- **Costes (los índices son brutos y algunos a mid):** 2 transacciones (abrir y cerrar) × patas × c × nocional relativo, el día del roll. c = 1 pb del nocional (base, ~2× semispread + comisión de una opción mensual líquida de SPY) y 3 pb (estrés). El veredicto de la puerta usa el estrés.
- **Criterios:**
  - Primario (alpha), igual que siempre: DSR ≥ 0,95 con N = 18 e IC95% bootstrap de ΔSharpe vs B&H > 0 (costes base).
  - **Puerta a paper** (costes estrés), las tres a la vez: ΔSharpe puntual ≥ 0; MaxDD ≤ 0,8 × MaxDD de B&H; CVaR 5% mensual ≤ el de B&H.
  - 007e además contra 007a en los mismos meses: si el IC de ΔSharpe incluye 0, el filtro no se adopta.
  - Se informa también (sin ser criterio): MaxDD a igual vol que B&H, peor mes, meses hasta recuperar, episodios 2008, 2018, 2020 y 2022.
- **Predicciones:** primario NO PASA en las 5. Puerta: 007a PASA; 007b NO PASA (drawdown casi de B&H); 007c NO PASA (Sharpe < B&H con costes); 007d NO PASA (ΔSharpe < 0); 007e no mejora a 007a.
- **Qué NO puede decir este test:** el payoff exacto de los spreads con ala (no hay índice de put spread 20/5 con historia larga) ni nada de asignación anticipada o dividendos de SPY. Eso lo medirán las cadenas reales de IBKR.
- **Después:** las que pasen la puerta van a paper en IBKR (fran autoriza órdenes solo en la cuenta paper), primer roll el 15-ene-2027. Antes, capturas diarias de cadena para medir el semispread real; si supera el supuesto de 1 pb, se repite el proxy con el coste medido (y se anota aquí). El paper (3-6 observaciones mensuales) valida ejecución y costes, no edge.
- **Descartada sin probar:** calendar spreads, por falta de evidencia a nivel índice y de datos (ver `ideas/options/README.md`).

### [007] Enmienda de datos (no es variante nueva; N sigue en 18) — 2026-12-20
Escrita **después** de ver una primera ejecución con datos defectuosos y **antes** de la definitiva. Se declara para que quede constancia.
- **Fallo 1:** `PUT_History.csv` de Cboe solo tiene 7 filas sueltas entre 1991 y 2006; es diario desde 2007-01-03. El estudio metía años enteros en un solo "mes" (enero 2001 +71,7%, skew mensual +6,85). El control por mediana de días entre datos no lo detectó.
- **Fallo 2:** `CLL_History.csv` cae -19,8% el 2009-10-16 con SPY a -0,75% y no lo recupera: imposible para un collar sin apalancamiento. Se trata como salto de nivel (error o empalme de la serie). Aviso adicional sin corregir: 2020-03-02, CLL +12,4% vs SPY +4,3%.
- **Regla añadida (`clean_level`), solo para índices de estrategia (el VIX no se toca):** se empieza tras el último hueco de más de 15 días naturales; un día cuyo retorno se aleja más de un 10% del intervalo [0, r_SPY] se anula (retorno 0); entre 5% y 10% solo se avisa. Justificación: con delta entre 0 y 1 y sin apalancamiento el retorno diario cae cerca de ese intervalo; un índice plano con SPY a -11% (put que protege, condor con delta ~0) es legítimo.
- **Historia de la regla, por transparencia:** una primera versión (|r_índice − r_SPY| > 10%, hueco > 10 días, aplicada también al VIX) era errónea: destrozaba el VIX (007e sin operar ningún mes), anulaba días buenos de CNDR y CLL en 2008 y 2020, y cortaba CLL hasta 2013 por un hueco de 11 días. El umbral de 15 días se eligió después de ver eso (decisión a posteriori); 007d no pasa con ninguno de los dos.
- **Consecuencia:** 007a y 007e solo tienen 2007-2023 (17 años, una crisis grande). La primera ejecución marcaba PASA en 007e: era un artefacto de los datos y no cuenta.

### [007] Opciones con riesgo definido — RESULTADO — 2026-12-20
Commit aa3ef47, ejecutado en el PC de fran. Datos Cboe descargados el 2026-12-20, cortados antes de 2024. Costes de estrés (3 pb por pata y transacción) salvo donde se indica.

| id | Proxy | Desde | CAGR | Vol | Sharpe | Sharpe B&H | ΔSharpe IC95% | DSR | MaxDD | MaxDD B&H | Peor mes | CVaR5% mes (B&H) | Puerta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 007a | PUT | 2007-01 | 5,4% | 11,3% | 0,43 | 0,58 | [-0,43, +0,07] | 0,47 | -33,0% | -50,8% | -17,7% | 8,7% (9,9%) | NO PASA |
| 007b | BXMD | 1993-02 | 8,6% | 12,9% | 0,53 | 0,56 | [-0,16, +0,08] | 0,84 | -43,3% | -50,8% | -15,6% | 9,0% (9,6%) | NO PASA |
| 007c | CNDR | 1993-02 | -0,9% | 7,0% | -0,44 | 0,56 | [-1,54, -0,49] | 0,00 | -57,3% | -50,8% | -8,8% | 6,1% (9,6%) | NO PASA |
| 007d | CLL | 2008-09 | 6,5% | 11,3% | 0,54 | 0,68 | [-0,44, +0,12] | 0,60 | -17,1% | -35,7% | -9,2% | 6,5% (10,0%) | NO PASA |
| 007e | PUT+VIX | 2007-02 | 6,4% | 10,1% | 0,56 | 0,58 | [-0,59, +0,67] | 0,64 | -26,4% | -50,8% | -19,5% | 7,6% (9,9%) | NO PASA |

- **Costes base (1 pb):** Sharpe 0,47 / 0,56 / 0,04 / 0,60 / 0,60. Primario (DSR ≥ 0,95, N=18): **0/5 pasan**.
- **Puerta a paper: 0/5.** 007a, 007d y 007e cumplen drawdown y CVaR pero tienen menos Sharpe que B&H; 007b no cumple ni el drawdown (0,85 × B&H); 007c pierde dinero (coste de estrés 4,9% anual y Sharpe 0,04 incluso con coste base).
- **007e vs 007a** (mismos meses): ΔSharpe +0,14, IC95% [-0,29, +0,74]. El filtro de VRP no se adopta. En feb-mar 2020 perdió más que SPY (-25,5% vs -19,4%): el filtro no protege de un crash que empieza dentro del mes.
- **Predicciones:** acertadas en el primario (0/5) y en 007b, 007c, 007d y 007e. **Fallada en 007a**: esperaba que pasara la puerta y tiene ΔSharpe -0,15. Con la muestra limpia (2007-2023) el put writing rinde por debajo de B&H en Sharpe, como ya decía la ficha de Cboe desde 2007 (0,50 vs 0,59).
- **Lectura:** en este periodo, vender opciones del S&P **reduce el riesgo** (menos drawdown y menos CVaR en 007a, 007d y 007e) pero **no mejora el retorno por unidad de riesgo**. La VRP existe, pero lo que cobra un vendedor sistemático mensual, después de costes y de las pérdidas de 2008 y 2020, no supera a tener SPY. Mismo patrón que [004] y [005]: herramientas de riesgo, no alpha. Al igualar la volatilidad con la de B&H, el MaxDD de 007a es -44% y el de 007e -40%: la reducción de drawdown viene sobre todo de tener menos exposición.
- **Límites:** PUT es un put vendido con colateral, no el spread 20Δ/5Δ: la versión con riesgo definido sigue sin probar. PUT solo es útil desde 2007 (17 años, 2 crisis grandes). CLL tiene un salto anulado (2009-10-16) y un +12,4% sospechoso que se ha dejado (2020-03-02, favorece a 007d). El umbral de hueco de 15 días se eligió a posteriori.
- **Decisión según el pre-registro:** ninguna pasa a paper como estrategia. No se retoca ninguna para que pase: una variante nueva iría con ficha nueva y N sube.
- **Siguiente paso:** seguir capturando cadenas de SPY a diario con IBKR. Eso sirve para medir los costes reales y para empezar un histórico propio con el que, dentro de 12 meses o más, probar el put spread de verdad en vez de con PUT.
- **Decisión de fran (2026-12-20):** no hay paper con estas estrategias. Se capturan cadenas de SPY a diario (solo lectura) para medir costes y acumular histórico propio; el put spread 20Δ/5Δ se probará con esas cadenas cuando haya ≥ 12 meses, con ficha nueva.

### [008] Conexión IBKR paper adelantada desde la fase 6 — 2026-12-20
- **Fase:** infraestructura (sin prueba; no suma a N).
- **Motivo:** el histórico de opciones es caro; cuanto antes se capturen cadenas propias, antes hay datos para la fase 2.
- **Qué:** `qr.broker.paper` (solo localhost, solo puertos 7497/4002, solo cuentas DU, órdenes desactivadas) y `qr.broker.chains` (capturas inmutables con bid/ask, sin mid, en `data/raw/options/ibkr/`). Script: `scripts/ibkr_check.py`.
- **Prueba real (domingo, mercado cerrado):** IB Gateway paper en 4002, cuenta DU verificada. Cadena de SPY de 2 vencimientos (21 y 22-dic), strikes ±3%: 176 contratos, 175 con bid/ask, 0 cruzados, datos retrasados (tipos 3 y 4). El subyacente sintético por paridad put-call (C - P + K, con mids solo para este control) tiene mediana 727,48 y 727,55, frente al cierre de 727,39: los datos son coherentes.
- **Límite:** IBKR solo devolvió su IV en 14 de 176 filas. No bloquea: la IV se calcula en la fase 2 desde bid/ask. **Pendiente** repetir con el mercado abierto. IBKR Desktop no abre el puerto de la API; hace falta Gateway o TWS.
- **Cautela:** sin suscripción OPRA los datos pueden llegar retrasados o vacíos; cada fila guarda `market_data_type`, y `coverage()` dice cuántas tienen bid/ask utilizable. `underlying_ref` se toma una vez al inicio de la captura, no es síncrono con cada opción: para calcular IV hay que tenerlo en cuenta.

### [008b] IBKR como fuente de precios — 2026-12-20
- **Fase:** infraestructura (no suma a N). Código: `qr.broker.history`, `qr.data.splice`, `scripts/download_ibkr.py`. Control: `reports/e008_data_check.csv`.
- **Qué se ha visto:** IBKR **no es más fiable que Yahoo en toda la historia**.
  - Desde 2010 coinciden en los 19 ETFs: correlación diaria ≥ 0,999 y diferencia de CAGR ≤ 0,02 puntos.
  - Antes, el `ADJUSTED_LAST` de IBKR omite dividendos (la mayoría de los SPDR no tiene ninguno hasta 2006) y no ajusta los splits de IWM y EFA del 2005-06-09: caídas falsas del -50% y -67%. SPY pierde 0,75 puntos de CAGR en 1993-2023.
  - Con SMART, TLT e IEF solo llegan a 2016 y 2017 (cambio de bolsa de cotización). Se completan pidiéndolos a ARCA.
- **Decisión:** Yahoo hasta 2009 e IBKR desde 2010, reescalado para que no haya salto. La construcción falla si las fuentes dejan de coincidir después de 2010. El control solo mira datos previos al holdout.
- **Consecuencia:** el hash de datos cambia (`a1cf57f9b94f`); los resultados [001]-[005] se calcularon solo con Yahoo y no se han repetido.

### [009]-[012] Tanda de ETFs — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de ejecutar ningún backtest. Fichas en `ideas/009..012`; N = 18 + 5 = **23** para las cuatro (1 + 1 + 2 + 1 configuraciones).
- **Evaluación:** 009 y 010 solo cuentan **después de publicarse** la regla (2008-07 y 2013-01): al no haber parámetros que ajustar, ese es su fuera de muestra. 011 usa walk-forward 5+1 años (todo posterior al artículo de 1999). 012 no tiene parrilla y se evalúa entera. Holdout 2024+ sellado.
- **Contaminación declarada:** los periodos posteriores a la publicación ya se han comentado en internet, y SPY 2008-2023 se ha usado en [004] y [005].
- **Ejecución y costes:** cierre de t+1; `costs.py`. El cambio de mes usa el calendario NYSE conocido de antemano.
- **Criterio alpha:** DSR ≥ 0,95 con N=23 e IC95% de ΔSharpe > 0 frente a buy & hold del mismo universo.
- **Puerta a paper** (la misma que en [007], con costes ×3), las tres a la vez: ΔSharpe ≥ 0; MaxDD ≤ 0,8 × benchmark; CVaR 5% mensual ≤ benchmark. Pasar la puerta **no** es tener edge: solo dice que merece la pena medir su ejecución.
- **Diagnósticos, sin efecto en el veredicto:** antes y después de publicar, nula de posiciones desplazadas en el tiempo, SPY como referencia.
- **Descartadas sin probar:** reversión a 1-2 días (IBS, RSI(2)), porque el efecto se concentra en la sesión siguiente y nuestra ejecución en t+1 la pierde; y la estructura temporal del VIX, porque solapa con [007e].
- **Predicción:** 0 de 4 pasan el criterio alpha. Las predicciones de cada una están en su ficha.

### [009]-[012] Tanda de ETFs — RESULTADO — 2026-12-20
Datos `a1cf57f9b94f`, pre-registro en el commit `a93cb32`. Salidas: `reports/e009_etf_batch.{json,csv}`, `reports/figures/e009_etf_batch.png`.

| | Evaluación | Sharpe | Bench | ΔSharpe [IC95%] | DSR (N=23) | MaxDD / bench | CAGR / bench | p desplaz. | Alpha | Puerta |
|---|---|---|---|---|---|---|---|---|---|---|
| 009 Cambio de mes SPY | 2008-07→2023 | 0,26 | 0,57 | -0,31 [-0,80, +0,15] | 0,17 | -14% / -47% | 2,7% / 11,0% | 0,38 | NO | NO |
| 010 Dual momentum | 2013→2023 | 0,55 | 0,58 | -0,03 [-0,36, +0,36] | 0,45 | -34% / -23% | 8,9% / 7,0% | 0,69 | NO | NO |
| 011 Momentum sectores | 2003-12→2023 | 0,53 | 0,53 | -0,01 [-0,19, +0,16] | 0,65 | -46% / -53% | 10,0% / 10,0% | 0,35 | NO | NO |
| 012 RSI+Bollinger | 2001-08→2023 | 0,17 | 0,44 | -0,27 [-0,62, +0,12] | 0,12 | -28% / -56% | 2,6% / 8,8% | 0,41 | NO | NO |

**Veredicto: 0 de 4 pasan el criterio alpha y 0 de 4 pasan la puerta a paper.** Las cuatro fallan la puerta al menos en ΔSharpe ≥ 0.
- **009:** Sharpe 0,42 antes de publicarse (SPY 0,37) y 0,26 después (SPY 0,57). Encaja con un efecto que se debilita al hacerse público, pero la diferencia entre periodos no se ha contrastado. No es solo el coste (0,72% al año): sin costes el Sharpe sería 0,35. El drawdown bajo se debe a estar invertida el 19% del tiempo.
- **010:** más CAGR que la cesta, pero con más riesgo: MaxDD -34%, al salir tarde de la caída de 2020 y entrar tarde en el rebote. Frente a SPY solo (Sharpe 0,77 en 2013-2023) pierde claramente. Comparar solo el CAGR con la cesta habría engañado.
- **011:** idéntica a la cesta de sectores en Sharpe y CAGR. El walk-forward eligió 12-1 en 16 de 21 ventanas, sin ventaja.
- **012:** invertida el 7% del tiempo. Las posiciones desplazadas al azar lo hacen igual o mejor el 41% de las veces: la señal no aporta.
- **Diagnóstico común:** ninguna se distingue de sus propias posiciones desplazadas en el tiempo (p entre 0,35 y 0,69). Las predicciones de las fichas se cumplen en lo esencial; en 010 no se había previsto el mayor drawdown.
- **Límites:** con 11-22 años de datos, un IC de ΔSharpe de ±0,2 a ±0,5 no descarta una ventaja pequeña. Esto es falta de evidencia de edge, no prueba de que no exista.
- **Conclusión:** con [004] y [005], ya son 8 familias de reglas sobre ETFs líquidos y ninguna da alpha. No se ajustan parámetros de estas cuatro ni pasan a paper. Quedan cerrados dos pendientes de la fase 0 (momentum cross-sectional y RSI+Bollinger), aquí sobre ETFs y no sobre acciones del Dow.
- **Siguiente paso:** pasar a fuentes de retorno con una razón económica distinta: prima de volatilidad ([007]) y posicionamiento COT (fase 3). Paper solo para medir ejecución y costes.

### [008c] Captura diaria de cadenas de SPY — 2026-12-20
- Solo lectura, sin estrategia asociada (decisión de fran en [007]). Vencimientos mensuales estándar a 65 días o menos, strikes a ±15%, bid/ask de la opción y precio de SPY pedido en el mismo lote.
- `scripts/capture_chain.py` solo actúa entre las 11:00 y las 11:30 ET de días de mercado y una vez al día. `scripts/schedule_capture.ps1` lo registra en el Programador de tareas. Necesita el PC encendido e IB Gateway con sesión iniciada.

### [013] COT en el selector de régimen (fase 3) — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de cruzar el COT con ningún retorno. Código: `qr.positioning.cot`, `qr.strategies.regime`, `qr.studies.e013_cot`.
- **Datos:** API oficial de la CFTC, informe legacy de solo futuros. S&P 500 (contrato grande + E-mini/5), oro COMEX y petróleo WTI. Activos operables: SPY (1993), GLD (2004), USO (2006). USO paga el coste de renovar futuros: se usa porque es lo que se podría operar, no por ser buen proxy del crudo.
- **Fecha de uso:** tercera sesión tras el martes del dato (viernes; lunes si hay festivo) y ejecución en la sesión siguiente. Los informes atrasados por los cierres de 2013 y 2018-19 y por ION (2023) se usan desde el fin de la puesta al día; antes de octubre de 2000 se suma una semana. **Supuestos:** la fecha final de ION (2023-03-31) y la periodicidad anterior a 2000 son estimaciones conservadoras, no fechas verificadas. La API da datos ya corregidos, no los de su día.
- **Variable:** posición neta / interés abierto, en percentil a 3 años. Extremo = ≥ 0,9 o ≤ 0,1. Valores de las instrucciones del proyecto, sin ajustar.

**A. ¿Predice el posicionamiento extremo el retorno a 4 y 8 semanas?**
- **Hipótesis enfrentadas:** (1) presión de cobertura: si los comerciales están muy vendidos, pagan una prima a los especuladores y el retorno posterior es **mayor**; (2) contraria: si los especuladores están muy comprados no queda quien compre y el retorno posterior es **menor**. Predicen signos opuestos para la misma variable, así que el contraste es bilateral. La literatura está dividida: Basu y Miffre (2013) a favor de (1); otros trabajos no encuentran efecto en materias primas.
- **Contraste:** retorno medio tras extremo alto menos tras extremo bajo. p-valor por desplazamiento circular, que respeta persistencia y solape. 3 activos × 2 grupos × 2 horizontes = 12 contrastes con corrección de Holm. Pasa si p corregido < 0,05 **y** el signo es el mismo en las dos mitades de la muestra.
- **Predicción:** 0 de 12 pasan. Habrá pocos episodios extremos independientes por activo.

**B. Selector de régimen con y sin COT**
- **Regla reconstruida** (el código original no está en este repo; los umbrales son los de [004] y [012]): ADX(14) > 20 y SMA50 por encima de la de hace 20 días → largo si SMA20 > SMA50; ADX > 20 y SMA50 sin subir → caja; ADX ≤ 20 → RSI+Bollinger. 1/3 por activo.
- **Con COT:** igual, pero sin largo en un activo mientras los no comerciales estén en percentil ≥ 0,9. Ataca el fallo conocido del selector: pullbacks agudos en tendencias alcistas, cuando la posición larga está abarrotada.
- 2 configuraciones sin parrilla → **N = 25**. Evaluación en 2006-2023, sin walk-forward porque no hay nada que ajustar. Benchmark: EW mensual de los 3 activos. Holdout sellado.
- **Criterios:** el COT **aporta** si el IC95% de ΔSharpe (con COT − sin COT) es > 0. Alpha y puerta a paper, como en [009]-[012].
- **Predicción:** el COT no aporta de forma demostrable y ninguno de los dos pasa el criterio alpha. Riesgo de la variante: en tendencias largas los especuladores están comprados casi siempre, así que el filtro puede quitar los mejores tramos.
- **Limitación:** no se prueba en cripto, donde el selector fallaba más, porque el COT de bitcoin empieza en 2017-12 y no deja 3 años de ventana con muestra suficiente.

### [013] COT en el selector de régimen — RESULTADO — 2026-12-20
Datos de precios `58c48b003d28`, pre-registro en el commit `bb3b11b`. Salidas: `reports/e013_cot.json`, `e013_cot_prediccion.csv`, `e013_cot_diagnostico.json`.

**A. Poder predictivo: 0 de 12 contrastes pasan.**
| | Retorno en exceso tras extremo alto | tras extremo bajo | p | p Holm | Episodios alto / bajo |
|---|---|---|---|---|---|
| SPY, comerciales, 4 sem. | +1,7% | +0,0% | 0,020 | 0,23 | 15 / 18 |
| SPY, comerciales, 8 sem. | +2,4% | -0,0% | 0,045 | 0,50 | 15 / 18 |
| SPY, no comerciales, 4 sem. | +0,3% | +1,5% | 0,046 | 0,50 | 24 / 18 |
| SPY, no comerciales, 8 sem. | +0,3% | +2,5% | 0,060 | 0,54 | 24 / 18 |
| GLD y USO, 8 contrastes | | | 0,56-0,89 | 1,00 | 7-16 |

- En oro y petróleo no hay nada: p altos y signos que cambian entre mitades de la muestra.
- En SPY hay un **indicio** con el signo de la hipótesis contraria, estable en las dos mitades, que no sobrevive a la corrección. Los cuatro contrastes de SPY son casi el mismo (comerciales y no comerciales son imágenes especulares), así que no son cuatro confirmaciones. No es evidencia; si se retoma, ficha nueva con una sola especificación.

**B. Selector con y sin COT (2006-07 → 2023-12, N=25).**
| | Sharpe | ΔSharpe vs EW [IC95%] | DSR | MaxDD | CAGR | Exposición | Alpha | Puerta |
|---|---|---|---|---|---|---|---|---|
| Sin COT | 0,39 | +0,18 [-0,29, +0,62] | 0,36 | -13% | 3,9% | 29% | NO | PASA |
| Con COT | 0,44 | +0,22 [-0,26, +0,68] | 0,43 | -13% | 4,0% | 23% | NO | PASA |
| EW (SPY, GLD, USO) | 0,21 | | | -49% | 3,4% | 100% | | |

- **El COT no aporta de forma demostrable:** ΔSharpe +0,05, IC95% [-0,10, +0,20].
- **La puerta a paper se pasa por un benchmark flojo, no por la señal.** Diagnóstico hecho después de ver el resultado:
  - USO cayó hasta un -98% (Sharpe -0,17): cualquier regla que esté casi siempre fuera gana a una cesta que lo mantiene.
  - Sin USO, el selector pierde: Sharpe 0,35 (sin COT) y 0,34 (con COT) frente a 0,62 de la cesta SPY+GLD.
  - Por activo pierde en SPY (0,43 frente a 0,52) y en GLD (0,13 frente a 0,38); solo gana en USO. El COT empeora el selector en SPY (0,43 → 0,31).
  - Frente a sus propias posiciones desplazadas al azar, p = 0,09 sin COT y 0,07 con COT.
- **Predicciones:** acertadas en A, en la aportación del COT y en el criterio alpha. No se previó que pasaran la puerta. El fallo es de diseño: se eligió un benchmark con un activo que pierde por construcción.
- **Recomendación:** no llevar el selector a paper pese a cumplir la letra de la puerta. Para próximas fichas, la puerta debe exigir también batir a la cesta sin su peor activo. No se cambia de forma retroactiva.
- **Conclusión de la fase 3:** el COT, usado con su fecha de publicación y con estos umbrales, no corrige el selector. Fase cerrada. Con esto queda también reevaluado el selector de régimen (fase 0), con regla reconstruida y sobre ETFs, no sobre acciones del Dow ni cripto.

### [014] Rama agresiva: asimetría positiva y CAGR a igual drawdown — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de programar el estudio y de ver ningún resultado. **8 pruebas sin parrilla → N = 25 + 8 = 33.** Holdout 2024+ sellado.
- **Motivo (petición de fran):** el Sharpe castiga igual la volatilidad al alza que a la baja y no dice nada del tamaño. Pregunta: ¿alguna estrategia, apalancada hasta tener **el mismo drawdown que SPY**, gana más que SPY? Si una estrategia tiene menos drawdown por unidad de riesgo (asimetría positiva, salida en bajistas largas), apalancarla puede dar más CAGR con el mismo peor momento. Todas las estrategias previas compartían un patrón: igual Sharpe, mucho menos drawdown. Esta entrada mide si ese patrón vale dinero.
- **Hipótesis económica común:** (1) el trend following cobra la infrarreacción y los flujos de cobertura, y su tramo **corto** gana en bajistas prolongadas (crisis alpha: asimetría positiva); (2) la venta de puts cobra la prima de volatilidad pero pierde en saltos: su pérdida y la ganancia del trend llegan en momentos distintos, así que combinadas tienen menos drawdown que por separado; (3) la volatilidad se agrupa y las caídas largas ocurren bajo la media de 200 sesiones (Faber 2007, Gayed y Bilello 2016): fuera del mercado ahí, el lastre del apalancamiento baja.
- **Apalancamiento y coste:** r_L = L·r − (L−1)·(rf + 1,5% anual), rebalanceo diario a L constante, con coste 3 pb sobre el nocional que hay que rehacer cada día (L·|L−1|·|r|). 1,5% = financiación de IBKR Pro para cuentas pequeñas; con futuros sería menor, así que es conservador. Cortos: 0,5% anual de préstamo sobre el nocional vendido, además de `costs.py`.
- **Métrica principal, CAGR@DD:** se busca L* ∈ [0, 3] tal que el MaxDD diario de r_L iguale el de SPY buy & hold en el mismo periodo; si con L = 3 sigue teniendo menos drawdown, se queda en 3. Se compara su CAGR con la de SPY. L* se elige mirando el periodo entero: es una **medida de riesgo comparable, no una regla operable** (el tamaño se fijaría a priori en paper).
- **Criterio rama agresiva (los tres):** (1) IC95% de ΔCAGR@DD > 0, bootstrap estacionario pareado (bloque medio 20 sesiones, 1000 réplicas, L* recalculado en cada réplica contra el MaxDD de SPY en esa réplica); (2) skew de los retornos mensuales de la estrategia > skew de SPY; (3) esperanza tras costes > 0: retorno mensual medio en exceso de rf > 0. Se informa también si L* ≤ 2 (posible con margen Reg-T en ETFs) o > 2 (exige futuros).
- **Se informa además, sin ser criterio:** Sharpe, DSR con N = 33 (para hablar de edge hace falta DSR ≥ 0,95), MaxDD, peor mes, y para el trend el porcentaje de operaciones ganadoras y el ratio ganancia media / pérdida media.
- **Pruebas** (costes de estrés en las de opciones, 3 pb por pata y transacción; `costs.py` ×1 en ETFs):
  | id | Estrategia | Periodo |
  |---|---|---|
  | 014a | Trend largo/corto en los 10 ETFs de UNIVERSE: signo del retorno a 12 meses, peso ∝ 1/vol 60d, cartera escalada a 10% de vol con la covarianza de 60d (bruto máximo 3), señal el primer día de mes | 2007-02 → 2023-12 |
  | 014b | 50% SPY + 50% 014a, rebalanceo mensual | igual |
  | 014c | 1/3 SPY + 1/3 PUT (007a) + 1/3 014a, rebalanceo mensual | 2007-02 → 2023-12 |
  | 014d | SPY si cierre > SMA200, si no T-bills; señal diaria, ejecución t+1 | 1994-01 → 2023-12 |
  | 014e-h | Reevaluación con CAGR@DD de 005 (defensiva), 007a, 007d y 007e, tal y como se ejecutaron | sus periodos |
- **Contaminación declarada:** 014a usa la especificación canónica (Moskowitz, Ooi y Pedersen 2012), pero [004] y [005] ya vieron el tramo largo de estos ETFs; el tramo corto no se ha visto. 014d se parece a 4c (SMA 50/200). 014e-h ya se vieron con otro criterio: cuentan en N porque un criterio nuevo es otra oportunidad de encontrar algo por azar.
- **Predicciones:** (2) skew > SPY se cumple en 014a, 014b, 014d y 005; (1) **0 de 8** con IC > 0, aunque varias tendrán ΔCAGR@DD puntual positivo (014a-d, 005). Con 17 años y 2-3 bajistas, el drawdown es una sola observación y el IC será ancho.
- **Si alguna pasa:** paper con apalancamiento fijado a priori (L = mínimo de 2 y L* redondeado a la baja) y ficha nueva. Si ninguna pasa, la conclusión será que la reducción de drawdown de estas reglas no compensa el coste de apalancarlas de forma demostrable.

### [014] Rama agresiva — RESULTADO — 2026-12-20
Pre-registro en `92ab55e`. Datos de precios `58c48b003d28` y Cboe de [007]. Salidas: `reports/e014_aggressive.{json,csv}`, `reports/e014_aggressive_equity.csv`. Bootstrap de 1000 réplicas.

| id | Desde | Sharpe (SPY) | DSR N=33 | MaxDD 1× | L* | CAGR a L* | CAGR SPY | ΔCAGR@DD [IC95%] | Skew mensual (SPY) | Pasa |
|---|---|---|---|---|---|---|---|---|---|---|
| 014a Trend L/S | 2007-03 | 0,43 (0,50) | 0,37 | -33% | 1,75 | 7,0% | 9,6% | -2,6 [-13,7, +12,9] | 0,00 (-0,56) | NO |
| 014b 50 SPY + 50 trend | 2007-03 | 0,60 (0,50) | 0,63 | -27% | 2,27 | 12,7% | 9,6% | +3,1 [-5,0, +9,2] | -0,49 (-0,56) | NO |
| 014c SPY + PUT + trend | 2007-03 | 0,54 (0,50) | 0,54 | -29% | 2,07 | 10,5% | 9,6% | +0,9 [-5,1, +5,0] | -0,89 (-0,56) | NO |
| 014d SPY > SMA200 | 1994-01 | 0,55 (0,48) | 0,82 | -22% | 2,61 | 13,0% | 10,0% | +2,9 [-5,4, +10,1] | -0,15 (-0,57) | NO |
| 014e = 005 defensiva | 2007-03 | 0,52 (0,50) | 0,50 | -17% | 3,00 (tope) | 7,6% | 9,6% | -2,0 [-9,2, +6,2] | -0,37 (-0,56) | NO |
| 014f = 007a put | 2007-01 | 0,37 (0,50) | 0,27 | -37% | 1,58 | 6,1% | 9,5% | -3,4 [-7,7, +0,8] | -1,61 (-0,55) | NO |
| 014g = 007d collar | 2008-09 | 0,52 (0,53) | 0,46 | -20% | 2,96 | 10,3% | 10,0% | +0,3 [-7,5, +8,9] | -0,26 (-0,95) | NO |
| 014h = 007e put+VRP | 2007-02 | 0,49 (0,49) | 0,46 | -28% | 2,18 | 8,9% | 9,4% | -0,5 [-8,6, +12,5] | -2,08 (-0,55) | NO |

La esperanza tras costes es positiva en las 8. Pasa el criterio de skew: 014a, b, d, e y g.

- **Veredicto: 0 de 8 pasan.** Ninguna tiene IC de ΔCAGR@DD por encima de 0, como predecía el pre-registro. Las cuatro con ΔCAGR puntual positivo son 014b (+3,1), 014d (+2,9), 014c (+0,9) y 014g (+0,3). En las cuatro, el IC va de unos -5 a +9 puntos.
- **014a, el caso "pocos aciertos grandes" de fran:** acierta el 42% de las 214 operaciones y gana 2,8 veces lo que pierde, con una esperanza por operación positiva (+0,49% del capital). Aun así, apalancado al drawdown de SPY rinde 2,6 puntos menos al año. El perfil es correcto (2008 +16,5%, 2022 +13%) pero no basta: pierde en 2009, 2016, 2018 y 2020, y su MaxDD (-33% de 2018 a 2020 con 12% de volatilidad) es demasiado grande para lo que rinde. Su skew mensual es ~0, no positivo: con 10 ETFs y frecuencia mensual no aparece la convexidad de los CTA.
- **014b y 014d son lo más prometedor hasta ahora, pero no son evidencia.** Combinar SPY con trend sube el Sharpe de 0,50 a 0,60, porque el trend gana justo cuando SPY cae. SMA200 apalancado 2,6× rinde 13,0% frente al 10,0% de SPY con el mismo -55%. Las dos tienen un IC de ±7 puntos: con 17-30 años y 2-3 bajistas, el MaxDD es una sola observación. Además, L* se eligió a posteriori; en el bootstrap, L* va de 1,0 a 2,6 en 014d.
- **Las reevaluaciones confirman [007]:** vender puts (014f, 014h) tiene skew muy negativo y, a igual drawdown, rinde menos que SPY. El collar (014g) empata. La defensiva (014e) toca el tope de 3× y aun así rinde menos.
- **Lección para la rama agresiva:** apalancar una estrategia con poco drawdown no fabrica rentabilidad si el Sharpe no es mayor. Las que mejoran a igual drawdown son las que **suben el Sharpe de la cartera** al combinarse con renta variable (014b) o al salir en bajistas largas (014d). Esto confirma lo que se explicó a fran sobre el Sharpe como "motor": el tamaño es una decisión aparte.
- **Siguiente paso:** el problema es de potencia estadística, no de parámetros. Ajustar umbrales sería data mining. La única forma honesta de avanzar con 014b y 014d es **más historia independiente**: mercado de EE. UU. desde 1926 (Ken French, retorno total diario), un periodo que este proyecto no ha usado nunca. Va en [015] con pre-registro.

### [015] Timing del mercado de EE. UU. 1926-1993 con CAGR a igual drawdown — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de descargar los datos. **2 pruebas → N = 35.**
- **Motivo:** en [014], 014d (SMA200) dio ΔCAGR@DD +2,9 puntos con un IC de ±7,7. Con 30 años no se distingue de cero. Este proyecto no ha usado nunca 1926-1993: 67 años con 1929-32, 1937, 1973-74 y 1987, una muestra independiente de la de [014] y con mucha más potencia. No se cambia nada de la regla.
- **Datos:** Ken French, `F-F_Research_Data_Factors_daily` (factor de mercado CRSP ponderado por capitalización, retorno total con dividendos; Mkt = Mkt-RF + RF). Descarga en el PC de fran. Se usa desde el inicio (1926-07) hasta 1993-12-31, para no solapar con la muestra de SPY de [014].
- **Contaminación declarada:** Faber (2007) y la literatura de timing con SMA200 usan estos años. El efecto está publicado: no es fuera de muestra para el mundo, solo para este proyecto. Lo que se contrasta es si la regla, con nuestros costes y nuestro criterio, aguanta en 67 años, no si se ha descubierto algo.
- **Pruebas:**
  - **015a** = 014d sin cambios: largo en el mercado si el índice de retorno total cierra por encima de su media de 200 sesiones; si no, RF. Señal al cierre de t, ejecución en t+1, 3 pb por cambio.
  - **015b** = vol targeting de [004] 4a con lookback 20 y objetivo 15%, peso min(1; 0,15/vol realizada) y rebalanceo semanal, que se había fijado en [004] como parte de la parrilla. Moreira y Muir (2017): la hipótesis es que la volatilidad alta no se paga con más retorno, así que reducir ahí exposición baja el drawdown por unidad de riesgo.
- **Apalancamiento, métrica y criterios:** idénticos a [014]: financiación RF + 1,5%, L* ≤ 3, CAGR@DD contra el mercado buy & hold en el mismo periodo, IC95% por bootstrap estacionario (bloque 20, 1000 réplicas), skew mensual > mercado y esperanza > 0. Se informa también el ΔSharpe pareado con su IC y el DSR con N = 35.
- **Predicciones:** 015a: ΔCAGR@DD puntual > 0 y skew > mercado, pero **IC que incluye 0** (el SMA200 sufre en los rebotes en V: 1932-33, 1938, 1975, 1987). 015b: ΔCAGR@DD puntual > 0, IC que incluye 0. Si alguna pasa, se busca primero el sesgo; los candidatos son el coste de financiación (en los años 30 el RF era casi 0) y el apalancamiento elegido a posteriori.

### [015] Timing del mercado de EE. UU. 1926-1993 — RESULTADO — 2026-12-20
Pre-registro en `a0a45b8`. Datos: French `F-F_Research_Data_Factors_daily` (CRSP 202610), descargado en el PC de fran. Salida: `reports/e015_us_market_1926.json`.

| | Periodo | Sharpe (mercado) | ΔSharpe [IC95%] | DSR N=35 | MaxDD 1× (mercado) | L* | CAGR a L* (mercado) | ΔCAGR@DD [IC95%] | Skew mensual (mercado) | Pasa |
|---|---|---|---|---|---|---|---|---|---|---|
| 015a SMA200 | 1927-03 → 1993 | 0,78 (0,42) | +0,36 [+0,12, +0,58] | 1,00 | -34% (-84%) | 3,0 (tope) | 22,6% (9,2%) | +13,4 [+1,6, +18,4] | +0,75 (+0,28) | **SÍ** |
| 015b Vol target | 1926-07 → 1993 | 0,51 (0,43) | +0,09 [-0,01, +0,18] | 0,98 | -67% (-84%) | 1,56 | 11,0% (9,3%) | +1,7 [-1,2, +3,7] | -0,49 (+0,28) | NO |

- **Predicciones:** 015b acertada (IC incluye 0; además falla el skew). **015a fallada: pasa los tres criterios**, y también el criterio alpha clásico (DSR ≥ 0,95 e IC de ΔSharpe > 0). Es la primera prueba del proyecto que lo consigue.
- **Como parecía demasiado bueno, se buscó el sesgo.** Diagnósticos hechos **después** de ver el resultado, sin efecto en el veredicto formal:
  - **Retraso en la ejecución.** Sharpe de la estrategia frente al del mercado:

    | Ejecución | 1927-1959 | 1960-1993 |
    |---|---|---|
    | t+1 | 0,83 / 0,46 | 0,72 / 0,37 |
    | t+2 | 0,76 / 0,46 | 0,52 / 0,37 |
    | t+5 | 0,65 / 0,46 | 0,45 / 0,37 |
    | t+10 | 0,56 / 0,46 | 0,37 / 0,37 |

    Una regla lenta como la SMA200 no debería perder la mitad de su ventaja por ejecutar 4 días más tarde, salvo que parte de esa ventaja venga de la autocorrelación a muy corto plazo.
  - **Autocorrelación diaria del índice (lag 1).** Fue de +0,13 a +0,29 en cada década de 1920 a 1980, de +0,08 en los 90 y es negativa desde 2000 (-0,04 a -0,15). Esto es el efecto conocido de precios rancios (*non-synchronous trading*) en índices históricos: el cierre del índice incluía acciones que no habían cotizado ese día. **No era operable**: el índice no se podía comprar a ese cierre (los futuros del S&P son de 1982 y SPY de 1993).
  - **Sin 1929-32**, la estrategia sigue por encima (0,88 frente a 0,62): no depende de un solo crash.
  - **En la era operable (1994-2023, [014] 014d)**, la ventaja es pequeña: Sharpe 0,55 frente a 0,48 e IC de ΔCAGR@DD [-5,4, +10,1].
- **⚠ Holdout contaminado para esta regla.** El CSV de French llega a 2026-10. En el diagnóstico de retrasos se calculó por error un Sharpe de 1994-2026 (0,56 frente a 0,52, con ejecución t+1), que entra en el holdout sellado. Solo se ha visto esa cifra agregada, solo para el SMA200 sobre el mercado de EE. UU., y no ha influido en ninguna decisión. Aun así, **el holdout 2024+ deja de estar limpio para 014d/015a**. Para el resto de estrategias sigue sellado. A partir de ahora, el loader de French corta en 2023-12-31.
- **Conclusión:** 015a pasa el criterio pre-registrado, pero **no se considera edge demostrado**. Una parte grande de la ventaja de 1927-1993 se explica por la autocorrelación de un índice que no se podía operar, y en el periodo operable la ventaja no es significativa. Lo que sí queda probado con 97 años de datos es la parte de riesgo: la regla evita la mayor parte de las bajistas largas (1929-32: -0,8% frente a -44% en el peor año), con skew positivo. Es la mejor candidata del proyecto para la rama agresiva, **con un edge esperado pequeño**: el de 1994-2023, no el de 1927-1993.
- **Según el pre-registro de [014]/[015], pasa a paper** con L = min(2, ⌊L*⌋) = 2: SPY 2× por encima de la SMA200 y T-bills por debajo. La decisión la toma fran (ver hilo).

### [016] Paper: SPY 2× con filtro SMA200 — PROTOCOLO — 2026-12-20
- **Decisión de fran (2026-12-20):** llevar 014d/015a a paper con L = 2, como marcaba el pre-registro. No es una variante nueva: N sigue en 35.
- **Regla:** al cierre de cada sesión se compara el cierre ajustado de SPY del día anterior con su SMA200. Si está por encima, posición objetivo de 2× NetLiq en SPY; si no, 0 (la caja rinde lo que pague IBKR). La orden es MOC, enviada entre 15:30 y 15:45 ET. Código: `qr.paper.sma200`, `scripts/paper_sma200.py`, `scripts/schedule_paper_sma200.ps1`.
- **Diferencia con el backtest:** el backtest reajusta 2× cada día; en paper solo se reajusta si el apalancamiento sale de [1,9, 2,1].
- **Protecciones:** solo localhost, solo puertos paper y cuentas DU (si no, se desconecta); solo SPY, solo MOC, nunca en corto y nunca por encima de 2,2× NetLiq. No se usa nunca con cuenta real.
- **Qué mide y qué no:** con 5-7 cambios al año, 3-6 meses no dicen nada del edge. Lo que se mide: (1) el deslizamiento entre el cierre y el precio MOC ejecutado; (2) las comisiones; (3) el coste de margen real frente al RF + 1,5% supuesto; (4) que la señal en vivo coincide con la del backtest el mismo día. Se revisa cada mes con `data/paper/sma200_journal.csv` y `sma200_fills.csv`.
- **Divisa:** la cuenta paper tiene la base en EUR (1.000.000). Para que se parezca al backtest (préstamo de 1× en USD, sin riesgo EUR/USD), el saldo se convierte una vez a USD con `scripts/paper_fx_to_usd.py`. `netliq()` convierte a USD con el ExchangeRate de IBKR. Las cifras del diario están en USD; el P&L de la cuenta en EUR incluye el tipo de cambio y no se compara con el backtest.
- **Requisitos:** IB Gateway paper abierto de 21:30 a 22:45 (hora de Madrid) los días de mercado, "Read-Only API" desactivado en Gateway, y saldo virtual en la cuenta paper.

### [017] Primas por aversión al apalancamiento y venta de volatilidad como satélite — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de programar y de descargar SVXY/VIX3M. **3 pruebas sin parrilla → N = 38.** Mismo criterio que [014]: CAGR@DD frente a SPY, con IC > 0, skew > SPY y esperanza > 0. Se informan también el ΔSharpe pareado y el DSR con N = 38. Holdout sellado. Las estrategias que lleva el hilo de replicación de redes (IBS, Turnaround Tuesday, breakout de USD/JPY y momentum a 12 meses) no se duplican aquí.
- **Hipótesis A, aversión al apalancamiento** (Frazzini y Pedersen 2014; Asness, Frazzini y Pedersen 2012): muchos inversores no pueden o no quieren apalancarse. Para buscar más retorno compran activos de beta alta y dejan los de beta y volatilidad bajas con más Sharpe. Quien sí puede apalancarse cobra esa diferencia. Encaja con el criterio CAGR@DD, que apalanca por construcción.
  - **017a, paridad de riesgo:** SPY, TLT, GLD y DBC (acciones, bonos largos, oro y materias primas), con peso ∝ 1/vol de 60 días, normalizados a suma 1 y rebalanceo mensual. Periodo 2006-05 → 2023-12. **Riesgo declarado:** 2006-2021 es un mercado alcista de bonos, lo que favorece la estrategia; 2022 la castiga.
  - **017b, sectores defensivos:** cesta equiponderada de XLP, XLU y XLV (consumo básico, utilities y salud), con rebalanceo mensual. Periodo 1999-01 → 2023-12. Es la versión con sectores del low-beta.
- **Hipótesis B, prima de la estructura temporal del VIX** (Simon y Campasano 2014): quien compra cobertura paga para que los futuros del VIX converjan a la baja cuando hay contango. Es una prima con skew muy negativo, por eso va como satélite pequeño.
  - **017c:** 85% SPY + 15% SVXY cuando VIX < VIX3M al cierre de t (contango), con ejecución en t+1; si no hay contango, ese 15% pasa a T-bills. Rebalanceo cuando cambia la señal y el primer día de cada mes. Se usa SVXY tal como cotizó: -1× hasta feb-2018 y -0,5× después. Periodo 2011-10 → 2023-12, que incluye el 5-feb-2018. Datos: precios ajustados de SVXY (IBKR/Yahoo) y VIX3M de Cboe, descargados en el PC de fran. Costes: 5 pb por lado en SVXY.
- **Predicciones:**
  - 017a: ΔCAGR@DD puntual > 0 e IC que incluye 0. 2022 se lleva buena parte de la ventaja.
  - 017b: IC que incluye 0, con skew > SPY.
  - 017c: ΔCAGR puntual ≈ 0 o negativo, **skew < SPY** (falla el criterio 2), y febrero de 2018 y marzo de 2020 como peores episodios.
  - **0 de 3 pasan.**

### [016] Nota de ejecución: cierres anticipados — 2026-12-23

- **Problema:** la ventana era fija, 15:30-15:45 ET. El 24-dic NYSE cierra a las 13:00 ET y la tarea se habría ejecutado con el mercado cerrado.
- **Cambio:** la ventana es ahora de 30 a 15 minutos antes del cierre de cada sesión (12:30-12:45 ET los días cortos), con disparos nuevos a las 18:33 y 18:41 de España. La señal, el tamaño y el tipo de orden no cambian.

### [018] SMA200 en otros índices de renta variable (robustez de 014d/015a) — PRE-REGISTRO — 2026-12-20
Escrito antes de programarlo. **1 prueba → N = 39.**
- **Motivo:** el holdout de SPY está contaminado para el SMA200 ([015]) y la ventaja en SPY 1994-2023 no es significativa. Si el efecto existe (las bajistas largas ocurren por debajo de la media de 200 sesiones), tiene que aparecer también en índices que no se han usado con esta regla. Si no aparece, el paper de [016] queda como prueba de ejecución y nada más.
- **Regla:** sin cambios respecto a 014d, aplicada por separado a QQQ, IWM, EFA y EEM. Cada ETF va al 25% si su cierre ajustado está por encima de su SMA200; si no, esa parte va a T-bills. Señal en t y ejecución en t+1, con costes `costs.py`. Rebalanceo al 25% el primer día de cada mes y cuando cambia una señal.
- **Benchmark:** cesta equiponderada de los 4 ETFs con rebalanceo mensual, en el mismo periodo (2004-02 → 2023-12, tras 200 sesiones de EEM). El CAGR@DD se mide contra el MaxDD de esa cesta, no contra el de SPY.
- **Criterios:** los de [014]; DSR con N = 39.
- **Predicción:** ΔCAGR@DD puntual > 0 y skew > cesta, pero IC que incluye 0. Si el IC fuera > 0, sería la primera prueba de que el SMA200 generaliza fuera de SPY en la era operable.

### [018] SMA200 en otros índices — RESULTADO — 2026-12-20
Salida: `reports/e018_sma200_other_indices.json`. Periodo 2004-01 → 2023-12.
| | Sharpe | ΔSharpe [IC95%] | DSR N=39 | MaxDD 1× | L* | CAGR a L* (cesta) | ΔCAGR@DD [IC95%] | Skew mensual (cesta) | Pasa |
|---|---|---|---|---|---|---|---|---|---|
| SMA200 en QQQ, IWM, EFA y EEM | 0,44 (0,42) | +0,03 [-0,28, +0,34] | 0,42 | -20% (cesta -58%) | 3,0 (tope) | 8,0% (8,5%) | -0,5 [-8,2, +10,1] | +0,46 (-0,51) | NO |

- **Por activo, Sharpe de SMA200 frente a buy & hold:** QQQ 0,59 frente a 0,64; IWM 0,17 frente a 0,37; EFA 0,47 frente a 0,28; EEM 0,27 frente a 0,29. Solo mejora en EFA. El drawdown baja a la mitad en los cuatro.
- **Predicción:** fallada en el signo puntual (esperaba ΔCAGR > 0), acertada en el skew y en el IC.
- **Conclusión:** el SMA200 **no generaliza** a otros índices en la era operable. Reduce el drawdown y vuelve el skew positivo en todos, pero no sube el Sharpe. Apalancado a igual drawdown rinde lo mismo o menos. Junto con [015], lo más probable es que **el SMA200 sea una herramienta de riesgo y no un edge**: la ventaja grande de 1927-1993 venía en buena parte de la autocorrelación de un índice no operable. El paper de [016] sigue en marcha como prueba de ejecución; no hay que esperar de él más rentabilidad que de SPY.

### [017] Resultado — 2026-12-20
Datos de SVXY (Yahoo) y VIX3M (Cboe) descargados en el PC de fran el 2026-12-20, cortados antes de 2024. 017c se ejecutó en el PC con un parche equivalente a la corrección de `load_svxy_vix` (alinear VIX y VIX3M por fechas comunes) y de la salida JSON. Repetido en la nube con el código del repo (commit 59dd01f) y mismos datos: cifras idénticas.

| | Periodo | Sharpe (SPY) | ΔSharpe [IC95%] | DSR N=38 | L* | ΔCAGR@DD [IC95%] | Skew mensual (SPY) | Pasa |
|---|---|---|---|---|---|---|---|---|
| 017a paridad de riesgo | 2006-06 → 2023 | 0,60 (0,51) | +0,09 [-0,32, +0,50] | 0,64 | 3,0 (tope) | +1,6 [-9,0, +11,0] | -0,21 (-0,58) | NO |
| 017b sectores defensivos | 1999-01 → 2023 | 0,44 (0,38) | +0,06 [-0,16, +0,27] | 0,51 | 1,51 | +1,2 [-4,0, +6,7] | -0,63 (-0,46) | NO |
| 017c SPY + satélite VIX | 2011-10 → 2023 | 0,87 (0,83) | +0,04 [-0,15, +0,20] | 0,80 | 1,10 | +4,0 [-3,9, +8,1] | -0,39 (-0,36) | NO |

- **Predicciones:** acertadas en el veredicto (0 de 3), en el IC de 017a y 017b y en el skew de 017c. Falladas en el skew de 017b (peor que SPY) y en el ΔCAGR puntual de 017c (+4,0, cuando esperaba ≈ 0).
- **017c depende de un día.** La señal pasó a *backwardation* el 2018-02-02, así que la estrategia salió de SVXY al cierre del 5 de febrero, justo antes de que cayera un -83% el día 6. Aun así, ese día 5 perdió un -8,4% y cerró 2018 en -14,4%, frente al -4,6% de SPY. Con un día más de retraso en la señal, el resultado habría sido muy distinto. Además, SVXY es -0,5× desde 2018: lo anterior no representa el producto actual. **Se descarta.**
- **017a:** necesita el tope de 3× y la ventaja viene del mercado alcista de bonos. Es lo que avisaba el pre-registro.
- **Conclusión:** ninguna de las primas por aversión al apalancamiento ni la venta de volatilidad pasa con estos datos. N = 39 tras [018].

### [019] Replicación crítica de 4 estrategias publicadas en redes (reel de italian_founder) — PRE-REGISTRO — 2026-12-20
*Nota administrativa: se commiteó como [016] (019a-d = 016a-d) y se renumeró a [019] para no chocar con las entradas [016]-[018] de la rama de la cartera agresiva, escritas en paralelo. N pasa de 39 a 43 por las 4 pruebas de [017]-[018]; el texto del pre-registro no cambia en nada más.*
Escrito y commiteado antes de descargar datos y de ejecutar nada. **4 pruebas principales (019a-d) → N = 43.** Las parrillas de sensibilidad, los otros mercados y los costes ×2/×3 son diagnósticos de robustez: no cambian el veredicto salvo como se indica abajo, y el DSR se informa también con N = 43 + nº de celdas probadas (cota pesimista). Holdout 2024+ sellado.
- **Motivo:** primera pieza de la fábrica de estrategias: idea publicada → código fiel → ¿se reproducen las cifras? → ¿hay ventaja real? Plantilla reutilizable en `replication/TEMPLATE.md`.
- **Fuente y lo que afirma:** reel de Instagram, backtest 2016-2026 "con datos tick y costes reales". Solo publica win rate, profit factor (PF) y años rentables. No publica CAGR, Sharpe, drawdown, exposición ni comparación con buy & hold: con esas tres cifras no se puede saber si hay ventaja.

  | id | Estrategia | Mercado | Win rate | PF | Años rentables |
  |---|---|---|---|---|---|

  | 019d | Momentum absoluto 12 meses | Nasdaq 100 | 61% | 1,64 | 8/11 |
  | 019a | IBS < 0,20 → compra, sale con IBS > 0,5 | S&P 500 | 62% | 1,40 | 10/11 |
  | 019b | Turnaround Tuesday (lunes bajo SMA25, sale martes) | Dow 30 | 58% | 1,52 | 9/11 |
  | 019c | Ruptura del rango de 6 h a las 06:00, OCO | USD/JPY | 48% | 1,19 | 9/11 |

- **Hipótesis económicas (antes de mirar):**
  - 019d: infrarreacción y flujos de cobertura que producen tendencia a 12 meses en índices (Moskowitz, Ooi y Pedersen 2012; Antonacci 2014). Es la misma familia que el SMA200 de [014d]/[015a]: se espera correlación alta con él.
  - 019a: reversión a la media a 1-5 días en índices amplios: los cierres cerca del mínimo reflejan presión vendedora de liquidez (ventas forzadas, rebalanceos) que proveedores de liquidez cobran al día siguiente (Pagonidis 2013, "The IBS effect"). Se ha publicado mucho desde 2013 y la reversión diaria del S&P se ha debilitado desde 2000 (autocorrelación negativa pero pequeña, ver [015]).
  - 019b: el efecto lunes negativo (French 1980) se invirtió tras 1987; una caída el lunes atrae compras de reversión el martes. Literatura débil; se espera mucha concentración en pocas operaciones.
  - 019c: la apertura de Tokio/Londres concentra flujo de órdenes e información macro; la ruptura del rango nocturno captaría continuidad. En FX mayor la evidencia de rupturas intradía rentables netas de costes es pobre desde los 2000.
- **Convención de tiempos (ambigüedades resueltas antes de ejecutar):**
  - "Hora del servidor" = GMT+2 en invierno y GMT+3 en verano, con el cambio de horario de EE. UU. (convención de brokers de CFD: las 00:00 del servidor son las 17:00 de Nueva York todo el año). Sensibilidad ±1 h en 019b y 019c.
  - **Instrumento:** ETF (QQQ, SPY, DIA) como instrumento principal porque es operable en IBKR con retorno total y costes conocidos; el índice (^NDX, ^GSPC, ^DJI) solo para extender la historia antes del ETF. Se informa además un escenario CFD: mismo precio con financiación nocturna de rf + 2,5% anual sobre el nocional mientras hay posición abierta. 019b y 019c requieren negociación casi 24 h: futuros (YM) o FX al contado.
  - 019d: señal con el cierre del último día de mes frente al del último día de mes 12 meses antes, ambos del índice de precios; ejecución en la **apertura** del primer día hábil del mes; sin posición, liquidez al T-bill. Win rate de dos formas: por mes invertido (cada revisión mensual = una operación) y por tramo continuo invertido.
  - 019a: con datos diarios, las 15:55 se aproximan con el cierre (IBS = (C − L)/(H − L) con OHLC sin ajustar; si H = L no hay señal). Entrada y salida al cierre del mismo día de la señal, con **2 pb extra por lado** por esa aproximación. La salida se comprueba desde la sesión siguiente a la entrada. Diagnóstico de sesgo: misma regla ejecutando en la apertura siguiente.
  - 019b: la media de 25 días es la de los 25 últimos cierres diarios **completos** (hasta el viernes), fija durante el lunes. Con datos diarios: entrada a min(apertura, SMA25) si el mínimo del lunes perfora la media; salida al cierre del martes.
  - 019c: barras horarias de Dukascopy (bid/ask), entrada con orden stop en el máximo/mínimo de las 6 barras previas a las 06:00 servidor, stop en el otro extremo, cierre a las 21:00 servidor, con el ask para comprar y el bid para vender.
- **Costes por lado:** ETF EE. UU. 3 pb (`costs.py`) + 2 pb extra en 019a; índices europeos 5 pb; futuros 2 pb; USD/JPY spread real de Dukascopy + 0,3 pips de deslizamiento en órdenes stop + comisión de 0,35 pb. Repetición con costes ×2 y ×3.
- **Periodos:** reproducción 2016-01-01 → 2023-12-31 (8 años; 2024-2026 está en el holdout sellado del proyecto, así que se compara la proporción de años rentables, no el número). Fuera de muestra "previo": desde lo más antiguo disponible (≥ 1993 en índices, 1986 en ^NDX) hasta 2015-12-31.
- **Métricas por estrategia:** win rate, PF, años rentables, nº de operaciones, retorno medio neto por operación, CAGR, Sharpe (exceso sobre T-bill), Sortino, MaxDD y su duración, exposición; lo mismo para buy & hold del mismo activo y para **B&H escalado a la exposición de la estrategia** (peso constante = exposición, resto en T-bill; mismo Sharpe que B&H, otra CAGR y otro MaxDD). Concentración: % del beneficio de las 5 mejores operaciones y del mejor año. DSR, IC95% bootstrap del Sharpe y de ΔSharpe frente a B&H (estacionario, bloque 20, 2000 réplicas).
- **Robustez:** parrillas IBS de entrada 0,10-0,30 (paso 0,05) × salida 0,4-0,7; momentum 6-12 meses; SMA 20-30 días; rango 4-8 barras. Otros mercados: 019a y 019b en Nasdaq 100, DAX y Euro Stoxx 50; 019d en S&P 500 y DAX; 019c en EUR/USD y GBP/USD.
- **Criterio de reproducción:** "reproduce" si win rate ±5 pp y PF ±0,25 del anunciado en 2016-2023 con costes ×1. Si no reproduce, se investiga instrumento, horario y costes antes de seguir, y se documenta.
- **Veredicto (decidido ahora):**
  - **Candidata a paper:** en el periodo completo pre-holdout (reproducción + previo), DSR ≥ 0,95 con N = 43 **e** IC95% de ΔSharpe frente a B&H > 0, **y además** PF > 1 con costes ×2, Sharpe > B&H en el periodo previo y en el de reproducción por separado, ≥ 2/3 de las celdas de la parrilla con Sharpe > B&H, y las 5 mejores operaciones < 50% del beneficio.
  - **Descartar:** Sharpe ≤ B&H en el periodo previo **y** en el de reproducción, o PF ≤ 1 con costes ×1.
  - **Seguir investigando:** el resto.
- **Predicciones:** 019d reproduce el win rate mensual (≈ 60-65%, es casi el de B&H), Sharpe parecido o algo mayor que B&H con mucho menos drawdown (evita 2000-2002 y 2008) pero DSR < 0,95 → **seguir investigando** y redundante con el SMA200. 019a reproduce de forma aproximada (win rate 60-70%, PF 1,2-1,6), Sharpe > B&H antes de 2016, más débil después; el escenario CFD se come gran parte → **seguir investigando**. 019b no reproduce con datos diarios del índice y depende de pocas operaciones (marzo 2020) → **descartar**. 019c tiene PF ≈ 1 neto de costes → **descartar**.
- **Orden de trabajo (una estrategia por sesión):** 019d y 019a en esta sesión (en ese orden); 019b y 019c después, con datos de futuros y de Dukascopy.

### [019] Replicación del reel: 019d (momentum 12 m) y 019a (IBS) — RESULTADO — 2026-12-20
Pre-registro en `d47d283`. Datos: Yahoo descargado en la nube con `scripts/download_replication.py` (hash pre-holdout `1c69bfd2e97e`), cortado en 2023-12-31. Salidas: `reports/replicacion_reel.md`, `reports/e019_replication.json`, `reports/e019_{019a,019d}_grid.csv`, `reports/figures/e019_016a_heatmap.png`, `reports/figures/e019_016d_sensitivity.png`. Bootstrap de 2000 réplicas. 019b y 019c, pendientes.

| | Anunciado WR / PF / años | Reproducido 2016-23 | Previo (hasta 2015) | Sharpe estr. (B&H) previo | 2016-23 | Completo | Exposición | ΔSharpe completo [IC95%] | DSR N=43 | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| 019a IBS SPY | 62% / 1,40 / 10 de 11 | 62% / 1,52 / 7 de 8 | 63% / 1,39 | 0,50 (0,41) | 0,65 (0,68) | 0,54 (0,48) | 25% | +0,06 [-0,33, +0,42] | 0,79 | seguir investigando |
| 019d Momentum NDX | 61% / 1,64 / 8 de 11 | 68% / 1,98 / 5 de 8 | 60% / 1,83 | 0,55 (0,47) | 0,73 (0,80) | 0,59 (0,53) | 79% | +0,06 [-0,13, +0,25] | 0,92 | seguir investigando |

- **019a IBS: reproduce** (win rate y PF dentro de la tolerancia). La regla funciona como dicen en número de aciertos, pero no demuestra ventaja: Sharpe 0,54 frente a 0,48 de SPY en 31 años, con un IC de ΔSharpe que va de -0,33 a +0,42. Frente a B&H a igual exposición (25%), gana 3 puntos de CAGR (8% frente a 5%) con más drawdown (-21% frente a -15%). Falla 4 criterios: DSR, IC, Sharpe 2016-23 por debajo de B&H (0,65 frente a 0,68) y solo el 65% de la parrilla bate a B&H (umbral 2/3). El mapa de la parrilla es suave, sin un pico aislado en 0,20/0,50: mejora con entradas más extremas (0,10) y salidas más tardías (0,6-0,7) y empeora con salida en 0,4. No hay señal de sobreajuste al parámetro publicado, pero tampoco se eligen parámetros nuevos con lo visto aquí.
  - **Muy sensible a costes:** ganancia media de 0,17% por operación. Con 5 pb por lado, PF 1,42; con ×2, 1,16; con ×3, 0,95. En SPY con orden MOC en IBKR el coste real se acerca más a 1 pb por lado, así que ×1 es conservador. Con 3 pb, el Sharpe de 2016-23 sería 0,78 frente a 0,68, por encima de B&H. El veredicto no cambia: el criterio estaba fijado.
  - **Escenario CFD (financiación de rf + 2,5%):** Sharpe 0,48, porque mantiene la posición pocas noches.
  - **Ejecución en la apertura siguiente (diagnóstico de look-ahead):** antes de 2016 sube a 0,64; en 2016-23 cae a 0,23. Desde 2016, el beneficio llega sobre todo en el hueco nocturno del día siguiente, así que operar al cierre (15:55 → MOC) es imprescindible. Es operable: el MOC de NYSE Arca admite órdenes hasta las 15:59. La aproximación del cierre en lugar de las 15:55 queda por comprobar con barras intradía.
  - **Otros mercados:** QQQ 0,73 frente a 0,40 (y 1,17 frente a 0,80 en 2016-23), DIA 0,49 frente a 0,43. **En Europa no funciona:** Euro Stoxx 50, -0,35 frente a 0,09. Los datos del DAX en Yahoo no sirven (el 16% de los días tienen máximo = mínimo y el 19% cierran en el máximo). La autocorrelación diaria de SPY es negativa y se ha hecho más negativa (-0,05 en 1993-2000, -0,14 en 2016-23); la del DAX y la del Euro Stoxx están cerca de 0. El efecto parece ligado a EE. UU. (subasta de cierre, flujos de ETF, cobertura de opciones), no a la renta variable en general.
  - Concentración baja (5 mejores operaciones = 19% del beneficio; mejor año 2020 = 16%).
- **019d Momentum: reproduce de forma aproximada, pero no dentro de la tolerancia** (68% / 1,98 frente a 61% / 1,64, contando cada mes invertido como una operación). **La diferencia se explica por el CFD:** con una financiación total de ~5% anual sobre el nocional (rf + 2,5-3%), el PF de 2016-23 baja a 1,65 y el win rate a 64%. Es decir, el reel probablemente opera un CFD con swap, y eso le cuesta unos 3-4 puntos de CAGR al año a esta estrategia, que está invertida el 79% del tiempo.
  - Lo que ofrece es protección, no rentabilidad: MaxDD -47% frente a -83% de B&H (evita 2000-02 y 2008), CAGR igual (14%). En 2016-23 rinde menos que B&H (15% frente a 19%; Sharpe 0,73 frente a 0,80): pierde en 2016, 2018 y 2022 (en 2022, -20%), porque la señal mensual sale tarde.
  - El win rate de 61% del reel no dice nada: **el de B&H mensual de QQQ en 2016-23 es 65%.**
  - Parrilla 6-12 meses: 6 de 7 baten a B&H en el periodo completo. Costes irrelevantes (cambia de posición ~0,5 veces al año). Otros mercados: SPY 0,52 frente a 0,48; DIA, DAX y Euro Stoxx por debajo de B&H.
  - **Redundante con 014d/015a (SMA200):** es la misma idea, filtro de tendencia lento con salida a liquidez. No añade una prueba independiente.
- **Predicciones:** acertadas para 019d (reproduce el win rate mensual, mismo Sharpe, mucho menos drawdown, DSR < 0,95) y para 019a en el veredicto. Fallada en 019a la parte de "más débil después de 2016": en SPY con 3 pb no se debilita, y en QQQ mejora.
- **Comparación con otra replicación pre-registrada:** [mayherprog/registered-backtests](https://github.com/mayherprog/registered-backtests) (2015-2022, 4 bloques) llega a lo mismo: el IBS en QQQ era su mejor estrategia y dejaba de batir a SPY al compararlo con B&H a igual exposición.
- **Conclusión:** ninguna es candidata a paper. Las cifras del reel son ciertas en lo que miden (aciertos y PF), pero esas cifras no distinguen una estrategia con ventaja de buy & hold. El IBS es lo único con un efecto económico propio (reversión diaria en EE. UU., cada vez más fuerte), y no está demostrado con el criterio del proyecto.
- **Siguiente paso:** (1) 019b Turnaround Tuesday, con futuros YM y SMA25 diaria; (2) 019c ruptura USD/JPY con Dukascopy; (3) posible entrada nueva pre-registrada: IBS en QQQ/SPY con ejecución MOC y barras de 5 min de IBKR, para validar las 15:55 y el coste real, sin reutilizar umbrales vistos aquí (0,20 / 0,50 fijos).

### [020] Momentum de industrias 1927-1993 (robustez de [011]) — PRE-REGISTRO — 2026-12-20
Escrito antes de descargar los datos. **1 prueba → N = 44** (cuenta las 4 de [019], en el PR 4).
- **Motivo:** en [011] el momentum de sectores (2003-2023) empató con la cesta. Con 20 años no se distingue una ventaja pequeña de cero. Probar la misma regla en 1927-1993, un periodo que el proyecto no ha usado, dice si el efecto existió alguna vez con potencia suficiente. Si existió y desapareció, es decaimiento; si nunca existió, se descarta la familia.
- **Hipótesis económica** (Moskowitz y Grinblatt 1999): la información sectorial se difunde despacio y los inversores infrarreaccionan, así que las industrias ganadoras de los últimos 12 meses siguen ganando unos meses más.
- **Datos:** Ken French, `12_Industry_Portfolios` mensual, ponderado por capitalización y con retorno total. RF del fichero de factores mensual. Periodo 1927-07 → 1993-12.
- **Regla:** el primer día de cada mes, comprar las 3 industrias con mayor retorno de t-12 a t-2. Se salta el último mes por la reversión a un mes y por los precios rancios. Pesos 1/3. Coste 10 pb por lado sobre la rotación, conservador para la época, aunque es irrelevante con esta rotación.
- **Benchmark:** las 12 industrias equiponderadas con rebalanceo mensual.
- **Contaminación:** el periodo de Moskowitz y Grinblatt (1963-1995) solapa con 1963-1993. Se informan aparte 1927-1962, que es limpio, y 1963-1993.
- **Criterio (alpha):** DSR ≥ 0,95 con N = 44 e IC95% del ΔSharpe pareado > 0, con bootstrap estacionario mensual (bloque 6, 2000 réplicas). Se informan también el MaxDD y el skew.
- **Predicción:** ΔSharpe puntual > 0 en las dos mitades. IC > 0 en el periodo completo, pero DSR < 0,95, así que **no pasa**. Aunque pasara, en 2003-2023 ([011]) el efecto no aparece: sería un caso de decaimiento, no una estrategia operable hoy.

### [020] Momentum de industrias 1927-1993 — RESULTADO — 2026-12-20
Datos: French `12_Industry_Portfolios` (CRSP 202610), con el bloque mensual ponderado por capitalización, y RF del fichero de factores mensual. Pre-registro en `2b2e736`. Salida: `reports/e020_industry_momentum.json`.

| | Sharpe (cesta EW) | ΔSharpe [IC95%] | CAGR (cesta) | MaxDD (cesta) | Skew (cesta) |
|---|---|---|---|---|---|
| 1927-07 → 1993 | 0,53 (0,43) | +0,10 [+0,02, +0,18] | 13,0% (10,8%) | -77% (-83%) | -0,20 (+0,49) |
| 1927-1962 (limpio) | 0,58 (0,47) | +0,12 [+0,02, +0,21] | 12,5% (9,9%) | -77% (-83%) | -0,13 (+0,65) |
| 1963-1993 (periodo del artículo) | 0,47 (0,39) | +0,07 [-0,05, +0,19] | 13,5% (11,8%) | -40% (-45%) | -0,39 (-0,34) |

DSR (N = 44) = 0,979. Rotación de 5,2 veces al año. **PASA el criterio alpha.**
- **Predicción fallada:** esperaba DSR < 0,95.
- **Búsqueda de sesgos:**
  - Sin supervivencia: CRSP incluye las empresas que desaparecieron.
  - Sin look-ahead: el peso de t solo usa retornos hasta t-2, y hay un test que lo comprueba.
  - Se salta el último mes, así que la autocorrelación por precios rancios de [015] apenas influye: la señal tiene un mes de margen.
  - El coste es irrelevante (0,5% al año con 10 pb).
- **Diagnóstico posterior (no cambia el veredicto):** 1994-2023 con los mismos datos de French da ΔSharpe +0,12 [-0,05, +0,28]. Es la misma magnitud en los tres tramos, unas +0,1 de Sharpe, estable durante 97 años. Es el resultado más consistente del proyecto.
- **El problema es la implementación.** En [011], con los 9 SPDR sectoriales en 2003-2023, la ventaja fue -0,01. Con las 12 industrias de French en el mismo periodo, +0,13. Puede deberse a:
  - el universo (French incluye Money, Telcm, BusEq y Other con otra composición);
  - el ritmo de operación ([011] usó datos diarios y walk-forward);
  - el azar: con 20 años, un IC de ±0,18 cubre las dos cifras.
- **Conclusión:** hay evidencia de un efecto pequeño (unas +0,1 de Sharpe, 1-2 puntos de CAGR al año) que se repite en 97 años y que **todavía no se ha demostrado operable con ETFs**. Siguiente paso honesto: ficha nueva [021] que replique exactamente la regla de [020] (top 3 de 12-1, mensual, sin walk-forward) con los SPDR sectoriales que existen hoy. Se evaluará en 1999-2023, sabiendo que ese periodo ya se vio en [011] y que cuenta en N.

### [021] Momentum de industrias con SPDR sectoriales (regla de [020] fija) — PRE-REGISTRO — 2026-12-20
**1 prueba → N = 45.** Los 9 SPDR de 1998, con la misma regla que [020]: el primer día de cada mes, las 3 con mayor retorno de t-252 a t-21 sesiones, a 1/3 cada una. Ejecución en t+1 y costes `costs.py`. Benchmark: la cesta EW mensual de los 9. Periodo: desde que hay 252 sesiones (1999-12) hasta 2023-12. Criterio alpha con N = 45.
- **Contaminación:** [011] ya vio este periodo con un walk-forward que eligió 12-1 en 16 de 21 ventanas, así que este resultado está casi visto.
- **Predicción:** ΔSharpe entre -0,05 y +0,05, con IC que incluye 0. **NO PASA.** Si se cumple, el efecto de [020] no es operable con este universo.

### [021] Momentum de industrias con SPDR — RESULTADO — 2026-12-20
2000-01 → 2023-12. Sharpe 0,47 frente a 0,42 de la cesta; ΔSharpe +0,04 [-0,12, +0,20]; DSR (N = 45) 0,52; CAGR 9,1% frente a 8,1%; MaxDD -46% frente a -53%. **NO PASA.** La predicción se cumple. Salida: `reports/e021_sector_momentum_fixed.json`.
- **Lectura conjunta con [020]:** la estimación puntual con SPDR (+0,04) es del mismo signo que con French (+0,07 a +0,13), pero 24 años no bastan para separarla de cero. Si el efecto real es de +0,1 de Sharpe, harían falta unos 60-80 años de datos para verlo con un IC por encima de cero, que es lo que muestran los 67 años de [020]. Es un efecto **plausible, pequeño y no demostrable** con lo que se puede operar hoy. No va a paper: no supera la puerta y la ventaja esperada (~1 punto de CAGR) es menor que el error de cualquier prueba en paper.

### [022]-[023] Baja volatilidad y reversión a largo plazo entre industrias, 1927-1993 — PRE-REGISTRO — 2026-12-20
Escrito y commiteado antes de programar el estudio. **2 pruebas → N = 47.** Mismos datos e infraestructura que [020]: French `12_Industry_Portfolios` mensual ponderado por capitalización, RF del fichero de factores, loader cortado en 2023-12.
- **Motivo:** la lección de [020]-[021] es que los efectos de +0,1 de Sharpe solo se ven con 60+ años. Las dos hipótesis siguientes son las más documentadas que se pueden contrastar con datos que ya están en disco y en un periodo que el proyecto no ha usado para ellas. Si alguna pasa, la versión operable con SPDR se pre-registra aparte, como [021].
- **[022] Baja volatilidad (aversión al apalancamiento).** Hipótesis (Black 1972; Frazzini y Pedersen 2014; Baker, Bradley y Wurgler 2011): los inversores que no pueden o no quieren apalancarse compran activos de beta alta para conseguir rentabilidad, y los benchmarks empujan en la misma dirección. Eso encarece lo volátil y abarata lo tranquilo: las industrias de baja volatilidad deberían tener más Sharpe que la media. [017b] lo probó con sectores defensivos en 1999-2023 y no pasó; aquí se prueba con 64 años. **Regla:** el primer día de cada mes, las 3 industrias con menor desviación típica de los retornos mensuales de t-36 a t-1, a 1/3 cada una.
- **[023] Reversión a largo plazo (sobrerreacción).** Hipótesis (De Bondt y Thaler 1985): los inversores extrapolan las malas noticias durante años; las industrias más castigadas a 3-5 años están baratas y revierten. **Regla:** el primer día de cada mes, las 3 industrias con menor retorno compuesto de t-60 a t-13. Se salta el último año para no mezclarse con el momentum de [020], que va en sentido contrario. Pesos 1/3.
- **Común:** coste 10 pb por lado sobre la rotación (igual que [020]). Benchmark: las 12 industrias equiponderadas con rebalanceo mensual. Periodo: desde el primer mes con historia suficiente (1929-07 en [022], 1931-07 en [023]) hasta 1993-12, informando aparte hasta 1962 y 1963-1993.
- **Criterio (alpha, el de [020]):** DSR ≥ 0,95 con N = 47 e IC95% del ΔSharpe pareado > 0 en el periodo completo; bootstrap estacionario mensual, bloque 6, 2000 réplicas. Se informan también CAGR, MaxDD, skew, beta frente a la cesta y la correlación de los excesos sobre la cesta de [022], [023] y [020].
- **Diagnóstico posterior, sin efecto en el veredicto:** 1994-2023 con los mismos datos.
- **Contaminación declarada:** los artículos citados usan acciones individuales, no industrias, y en parte estos mismos años. Para el proyecto es una muestra nueva para estas reglas; para el mundo, no.
- **Predicciones:**
  - [022]: ΔSharpe puntual > 0 en el completo y en 1963-1993, pero **IC que incluye 0** en el completo: en 1929-32 las utilities eran la industria especulativa y de beta alta, así que la etiqueta "baja volatilidad" cambia de industria a lo largo del tiempo. **NO PASA.**
  - [023]: ΔSharpe puntual entre -0,05 y +0,05, IC que incluye 0. A nivel de industria, la reversión a largo plazo es mucho más débil que en acciones. **NO PASA.**

### [022]-[023] Baja volatilidad y reversión entre industrias — RESULTADO — 2026-12-20
Pre-registro en `0a98310`. Mismo CSV de French que [020]. Salida: `reports/e022_industry_lowvol_reversal.json`. Tests en `tests/test_e022.py` (causalidad de las dos reglas).

| | Periodo | Sharpe (cesta EW) | ΔSharpe [IC95%] | DSR N=47 | CAGR (cesta) | MaxDD (cesta) | Skew (cesta) | Beta | Pasa |
|---|---|---|---|---|---|---|---|---|---|
| [022] baja vol | 1929-07 → 1993 | 0,44 (0,39) | +0,05 [-0,04, +0,14] | 0,90 | 9,8% (9,9%) | -74% (-83%) | +0,26 (+0,50) | 0,75 | NO |
| | 1929-1962 | 0,45 (0,40) | +0,05 [-0,05, +0,16] | | 8,0% (8,3%) | | | 0,74 | |
| | 1963-1993 | 0,43 (0,39) | +0,04 [-0,14, +0,22] | | 11,9% (11,8%) | -43% (-45%) | | 0,80 | |
| | diag. 1994-2023 | 0,54 (0,59) | -0,05 [-0,26, +0,15] | | 8,6% (10,4%) | -36% (-50%) | | 0,73 | |
| [023] reversión 5-1 años | 1931-07 → 1993 | 0,47 (0,46) | +0,01 [-0,08, +0,09] | 0,93 | 11,9% (11,3%) | -63% (-67%) | +1,42 (+0,68) | 1,02 | NO |
| | 1931-1962 | 0,52 (0,52) | +0,01 [-0,12, +0,12] | | 11,7% (10,8%) | | | 1,04 | |
| | 1963-1993 | 0,40 (0,39) | +0,01 [-0,13, +0,14] | | 12,1% (11,8%) | -47% (-45%) | | 0,99 | |
| | diag. 1994-2023 | 0,59 (0,59) | +0,00 [-0,18, +0,20] | | 11,8% (10,4%) | -51% (-50%) | | 1,08 | |

- **Predicciones:** acertadas en el veredicto de las dos (0 de 2), en el signo y el IC de [022] y en el rango de [023]. El mecanismo que anticipé para [022] (utilities especulativas en 1929-32) no es lo que pesa: la cartera es casi siempre Telcm, NoDur y Utils (80%, 70% y 62% del tiempo), así que es una cartera defensiva casi fija, no una rotación.
- **[022]:** mismo CAGR que la cesta con beta 0,75 y 10 puntos menos de MaxDD. Es la anomalía de baja volatilidad en su forma más débil: menos riesgo por el mismo retorno, pero una mejora de Sharpe de +0,05 que 64 años no separan de cero. En 1994-2023 el signo se invierte. Coincide con [017b]. La DSR de 0,90 viene del Sharpe absoluto, no de la ventaja.
- **[023]:** no hay nada. ΔSharpe ≈ 0 en los cuatro tramos, beta 1. El skew alto (+1,4) es de 1932-33: compra lo más hundido justo antes del rebote.
- **Correlación de los excesos sobre la cesta:** baja vol / momentum +0,16, reversión / momentum -0,07, baja vol / reversión -0,07. Son apuestas casi independientes, pero combinar tres ventajas que no se distinguen de cero no produce una que sí se distinga sin un nuevo pre-registro, y añadiría pruebas.
- **Conclusión:** la familia "rotación entre 12 industrias" queda agotada con tres reglas canónicas (momentum, baja volatilidad y reversión). Solo el momentum ([020]) muestra un efecto estable, y es demasiado pequeño para operarlo con SPDR ([021]). **No se prueban más variantes de esta familia**: cambiar ventanas o número de industrias sería data mining. N = 47.
- **Siguiente paso propuesto:** cambiar de familia hacia fuentes de retorno con más señal por operación que la rotación de índices (p. ej. la VRP con cadenas propias de SPY en cuanto [008c] tenga historia, o el COT en materias primas, donde los hedgers tienen un motivo económico claro para pagar prima).

### [037] IBS con tendencia y volatilidad objetivo — PRE-REGISTRO — 2026-12-22
Escrito y commiteado antes de programar las reglas y de descargar datos. Encargo de fran con reglas, controles y criterios de descarte cerrados. **19 pruebas (9 + 9 + 1) → N = 124** (105 tras [036], contando los PR 5-11 sin fusionar). El objetivo es descartarlas.
- **Hipótesis económicas:** en [`ESTRATEGIAS.md`](ESTRATEGIAS.md).
- **Datos:** SPY y QQQ diarios de Yahoo, OHLC ajustado; ^IRX para la liquidez (0 % donde falte). Ajuste hasta 2015-12-31, validación desde 2016-01-01. La descarga del ajuste se corta en 2015: la validación no está en disco hasta que fran apruebe los parámetros.
- **Contaminación declarada:** [004] 4a (vol objetivo en SPY, hasta 2023), [015] 015b y [019a]/[035] (IBS, hasta 2023) ya vieron 2016-2023. [019a] con ejecución en la apertura siguiente dio Sharpe 0,64 antes de 2016 y 0,23 en 2016-2023. Para estas reglas solo 2024+ está sin ver, y además es el holdout sellado del proyecto.
- **Ejecución:** señal al cierre de t, apertura de t+1. 2 pb por lado; repetición con 4 pb. Exposición total ≤ 100 %.
- **037a, IBS con tendencia:** IBS < 0,20 y cierre > SMA200 → compra 50 % del capital en ese activo. Sale con IBS > 0,80 o 5 sesiones. Parrilla: entrada 0,15/0,20/0,25 × salida 0,7/0,8/0,9.
- **037b, vol objetivo:** SPY, min(1, 12 % / vol 20 d), reajuste solo si cambia más de 10 puntos. Parrilla: 10/12/15 % × 20/40/60 días.
- **037c:** 80 % de 037b + 20 % de 037a, sin optimizar.
- **Interpretaciones fijadas aquí, porque el encargo no las cierra:**
  1. La sesión de entrada cuenta como la 1; tras el cierre de la 5 se vende en la apertura siguiente.
  2. Una nueva entrada exige estar fuera al cierre de t: no se vende y recompra en la misma apertura. Máximo = mínimo no da señal de entrada ni de salida por IBS; el límite de 5 sesiones sigue contando.
  3. El peso se fija al entrar y luego deriva; no se reajusta el otro activo. Si la suma pasara del 100 %, se recorta la compra. Antes de que QQQ tenga SMA200, su mitad queda en letras.
  4. En 037b, el cambio de 10 puntos se mide contra el último peso aplicado.
  5. Control de 037b: peso fijo igual a la exposición media del mismo periodo, reajustado cada mes, mismos costes.
  6. Control de 037a: mismo número de operaciones y mismas duraciones por activo, en días al azar con cierre > SMA200, sin solapes. El percentil se mide sobre el **Sharpe** (métrica principal del proyecto); el del CAGR se informa sin efecto en el veredicto.
  7. Cartera: dos subcuentas que se reequilibran a 80/20 el primer día de cada mes.
  8. Evaluación de todo desde la primera sesión en la que SPY tiene SMA200.
- **Descarte (criterios de fran):**
  - 037a: Sharpe ≤ percentil 95 de las entradas al azar.
  - 037b: Sharpe ≤ el de su control.
  - Cualquiera: deja de cumplir lo anterior con 4 pb.
  - Cualquiera: solo funciona con un parámetro. Se concreta en que menos de 5 de los otros 8 puntos de la parrilla cumplen el mismo criterio, cada uno contra su propio control.
- **Veredicto final:** *descartada* si falla algún criterio en el ajuste o en la validación. *Pasa a paper* si los cumple todos y además, en la validación, IC95 % del ΔSharpe frente a su control > 0 y DSR ≥ 0,95 con N = 124. *Dudosa* si cumple los de descarte pero no estos dos.
- **Parámetros que se proponen para validar:** los base (0,20/0,80/5 y 12 %/20 d), salga lo que salga en la parrilla. La sensibilidad sirve para descartar, no para elegir.
- **Predicción:** 037a supera el percentil 95 en el ajuste (el efecto existía antes de 2016), con margen estrecho con 4 pb. 037b mejora el Sharpe de su control en 0,05-0,15 con un IC que incluye 0. Ninguna llega a "pasa a paper".

### [037] Enmienda antes de descargar datos — 2026-12-22
El control de 037a es una distribución, no una serie. Para el IC95 % del ΔSharpe que exige "pasa a paper", la serie de control de 037a es el retorno diario medio de las 1.000 simulaciones al azar: misma exposición media y mismo filtro de tendencia, sin IBS. Es más exigente que una simulación suelta, porque promediar quita ruido. No cambia los criterios de descarte.

### [037] Resultado del AJUSTE (1993-11-12 → 2015-12-31) — 2026-12-22 — ninguna descartada todavía; validación sin abrir
Código: `qr.studies.e037_ibs_trend_voltarget`, `qr.backtest.open_exec`, `qr.strategies.{ibs_trend,vol_target}`. Tablas completas, parrillas y resultado por año: [`reports/e037_ajuste.md`](reports/e037_ajuste.md). Yahoo, hash `6c0ca2a40c8e`, descargado cortado en 2015-12-31.

| 2 pb por lado | CAGR | Vol. | Sharpe (con 4 pb) | MaxDD | Exposición | Operaciones |
|---|---|---|---|---|---|---|
| 037a IBS con tendencia | 5,4 % | 7,4 % | 0,41 (0,31) | −13,7 % | 20 % | 809 |
| 037b Vol objetivo | 7,4 % | 11,8 % | 0,45 (0,44) | −35,9 % | 78 % | 301 reajustes |
| 037c Cartera 80/20 | 7,1 % | 10,2 % | 0,47 (0,45) | −29,9 % | 66 % | — |
| Control de 037b (peso fijo) | 7,7 % | 14,7 % | 0,40 (0,40) | −45,5 % | 78 % | — |
| SPY B&H | 8,9 % | 19,1 % | 0,41 | −55,2 % | 100 % | — |

- **Criterios de descarte, 037a:** percentil 98,1 del azar (Sharpe 0,41 frente a p95 = 0,34) ✓; con 4 pb, percentil 98,7 ✓; 6 de 8 vecinos ✓. **Sobrevive.**
- **Criterios de descarte, 037b:** Sharpe 0,448 frente a 0,404 ✓; con 4 pb 0,445 frente a 0,404 ✓; 8 de 8 vecinos ✓. **Sobrevive, por poco:** ΔSharpe +0,04 con IC95 % [−0,11; 0,19].
- **Lo que no demuestran.** 037a tiene el mismo Sharpe que SPY (ΔSharpe −0,00 [−0,39; 0,36]): elige mejor que el azar, pero eso no la hace mejor que comprar y mantener. DSR con N = 124: 0,25, 0,31 y 0,35. Muy lejos de 0,95.
- **El criterio de costes dobles casi no exige nada a 037a:** sus entradas al azar también pagan 4 pb y operan lo mismo, así que caen a la vez. Lo informativo es el Sharpe absoluto, que baja de 0,41 a 0,31, por debajo de SPY. Ganancia media neta por operación 0,19 %; el coste que la deja en cero ronda los 11 pb por lado.
- **Post hoc, sin efecto en los criterios:** partido en dos, 037a queda en el percentil 88,5 en 1993-2000 y en el 95,0 justo en 2001-2015. 037b pierde contra su control en 1993-2000 (0,69 frente a 0,73) y gana en 2001-2015 (0,33 frente a 0,27). En 2008 cae un 18 % y su control un 29 %; en 2001 cae más que él (−14 % frente a −8 %).
- **La cartera es casi la 037b:** correlación diaria 0,99. Entre candidatas, 0,49.
- **Datos:** en 1993-1995 la apertura de SPY en Yahoo coincide con el máximo o el mínimo del día en el 22-40 % de las sesiones (menos del 3 % desde 2002). La ejecución en la apertura de esos años es poco fiable.
- **Error encontrado al verificar, corregido después de ver los resultados.** Una reimplementación independiente desde los precios crudos discrepaba en 8 operaciones: el IBS que vale exactamente 0,20 u 0,80 caía a un lado u otro del umbral por ruido de coma flotante. Ahora se redondea a 4 decimales. Efecto en 037a: Sharpe 0,401 → 0,407, percentil 98,5 → 98,1; los criterios salen igual antes y después. Tras corregirlo coinciden las 807 operaciones cerradas.
- **Predicciones:** 037a acertada, con más margen del previsto a costes dobles por lo dicho arriba. 037b: ΔSharpe +0,044, justo por debajo del rango predicho (0,05-0,15), con IC que incluye 0.
- **Siguiente decisión (de fran):** aprobar los parámetros base sin cambios y abrir la validación. No se propone 0,20/0,70 aunque dé 0,53: elegirlo ahora sería ajustar a la muestra. **N = 124.**

### [037] Aprobación y validación por tramos — 2026-12-23
Escrito antes de descargar ningún dato de 2016 en adelante para este estudio. fran aprueba los parámetros base sin cambios (0,20/0,80/5 sesiones; 12 %/20 días) y elige validar por tramos.
- **Tramo 1, 2016-01-01 → 2023-12-31:** mismos criterios de descarte que en el ajuste. La candidata que falle alguno queda **descartada** y 2024+ no se abre para ella. La descarga se corta en 2023-12-31.
- **Tramo 2, 2024-01-01 en adelante:** solo para las que sobrevivan, una sola vez. Los criterios se aplican entonces a la validación completa (2016 en adelante); 2024+ por separado se informa, porque tres años solos no deciden nada.
- **Cartera 037c:** necesita las dos candidatas. Si cae una, cae la cartera. En el tramo 1 se informa igual.
- Los criterios, controles, costes y N = 124 no cambian: no hay variantes nuevas.

### [037] Validación, tramo 1 (2016-01-04 → 2023-12-29) — 2026-12-23 — sobreviven las dos
Commiteado antes de descargar 2024+. Tablas: [`reports/e037_validacion_2016_2023.md`](reports/e037_validacion_2016_2023.md). Yahoo, hash `28a8eb7af86a`; los precios hasta 2015 son idénticos a los del ajuste.

| 2 pb por lado | CAGR | Vol. | Sharpe (con 4 pb) | MaxDD | Exposición |
|---|---|---|---|---|---|
| 037a | 10,1 % | 7,8 % | 1,07 (0,96) | −11,7 % | 23 % |
| 037b | 10,8 % | 11,3 % | 0,83 (0,82) | −15,1 % | 81 % |
| 037c | 10,8 % | 10,0 % | 0,92 (0,90) | −13,3 % | 70 % |
| Control de 037b | 11,2 % | 14,8 % | 0,68 (0,68) | −27,8 % | 81 % |
| SPY B&H | 13,2 % | 18,4 % | 0,68 | −33,7 % | 100 % |

- **037a:** percentil 99,8 del azar (p95 = 0,82) ✓; con 4 pb ✓; 8 de 8 vecinos ✓ (0,25/0,7 empata justo en el percentil 95).
- **037b:** 0,83 frente a 0,68 ✓; con 4 pb ✓; 8 de 8 vecinos ✓, pero con ventana de 60 días la mejora es de 0,01-0,03.
- **¿Demasiado bueno?** El Sharpe de 037a sube de 0,41 a 1,07. Comprobado antes de seguir: las 356 operaciones cerradas coinciden con la reimplementación independiente. No aparece ningún error, pero sí **concentración** (post hoc): solo QQQ da 1,35 y solo SPY 0,48; sin 2020 (+34,8 %) baja a 0,72.
- **Sigue sin ser significativo:** ΔSharpe de 037a frente a SPY +0,39 [−0,34; 1,08]; de 037b frente a su control +0,14 [−0,13; 0,39]. DSR 0,66 y 0,39.
- **Decisión según lo aprobado:** se abre 2024+ para las dos, una sola vez.

### [037] Validación completa (2016-01-04 → 2026-12-21) y VEREDICTO — 2026-12-23
Tablas: [`reports/e037_validacion_completa.md`](reports/e037_validacion_completa.md). Yahoo, hash `221ceb2d9467`.

| 2 pb por lado | CAGR | Vol. | Sharpe (con 4 pb) | MaxDD | Sharpe solo 2024+ |
|---|---|---|---|---|---|
| 037a | 8,5 % | 8,0 % | 0,78 (0,66) | −11,7 % | 0,12 |
| 037b | 11,3 % | 11,6 % | 0,78 (0,78) | −15,1 % | 0,67 |
| 037c | 10,8 % | 10,3 % | 0,83 (0,81) | −13,3 % | — |
| Control de 037b | 12,3 % | 14,7 % | 0,71 (0,71) | −28,3 % | 0,78 |
| SPY B&H | 14,2 % | 17,8 % | 0,71 | −33,7 % | 0,79 |

- **037a, IBS con tendencia: DUDOSA.** Cumple los criterios de descarte: percentil 97,3 del azar ✓, con 4 pb ✓, 6 de 8 vecinos ✓. No cumple los de paper: DSR 0,48; ΔSharpe frente a su control +0,26 [−0,31; 0,80]. En 2024+, lo único no visto, queda en el **percentil 38 del azar** (140 operaciones, 0,08 % netos de media). La ventaja de la validación viene de 2020-2021 y de QQQ. Tres años son pocos para probar que ha desaparecido, pero no hay nada que justifique operarla.
- **037b, volatilidad objetivo: DESCARTADA por el criterio de los vecinos.** La regla base gana a su control (0,78 frente a 0,71) y aguanta 4 pb, pero solo 4 de 8 vecinos lo hacen; se exigían 5. Con ventana de 20 días ganan los tres objetivos, con 40 dos y con 60 ninguno. En 2024+ pierde contra su control (0,67 frente a 0,78). Lo que sí se repite en ajuste y validación es menos caída que el control (−15 % frente a −28 %; −36 % frente a −46 %): sirve para gestionar riesgo, no para ganar más por unidad de riesgo. Coincide con [004] y [015].
- **037c, cartera 80/20: DESCARTADA**, porque necesita las dos. Informativo: Sharpe 0,83 frente a 0,71 de SPY, ΔSharpe +0,12 [−0,13; 0,36], DSR 0,55.
- **El umbral de 5 de 8 lo fijé yo** antes de ver datos, para concretar "solo funciona con un parámetro". Con 4 de 8 habría sobrevivido como dudosa; tampoco iría a paper.
- **Datos:** la primera ejecución llegaba al 23-dic, pero Yahoo no tenía la sesión del 22 y daba la del 23 a medias. Se cortó en el 21-dic y se repitió. Ningún criterio cambia. Las 497 operaciones coinciden con la reimplementación independiente. Las dos sesiones que faltan frente al calendario (2018-12-05 y 2025-01-09) son lutos nacionales con la bolsa cerrada.
- **Predicción:** acertada en que ninguna pasa a paper.
- **Holdout:** 2024+ de SPY y QQQ queda **visto** para IBS y para volatilidad objetivo. No sirve ya como prueba limpia de variantes de estas dos familias.
- **Decisión:** nada va a paper. No se prueban más variantes de ninguna de las dos. La pendiente 5 (IBS con put credit spreads) pierde su base: añadiría costes de opciones a una señal que no se ha demostrado. **N = 124.**

### [039] Batería de casos de respuesta conocida para el proceso de validación — PRE-REGISTRO — 2026-12-24
Commiteado antes de ejecutar. Solo se ha depurado el código con 2 mundos por caso y otra semilla. **No prueba estrategias ni usa datos reales: N no cambia.** El ID [038] lo usa otra rama (PR 14).
- **Pregunta:** los tests de [003] comprueban cada pieza por separado. ¿Acierta el proceso completo (integridad → motor con costes y t+1 → `validate` con N = 124 → veredicto) cuando se sabe la respuesta? La idea de la batería viene del motor de auditoría que describe HMA Quant.
- **Diseño:** 200 mundos simulados por caso, 15 años diarios, volatilidad persistente y colas gruesas, mercado con Sharpe 0,45, 3 pb por lado, 500 réplicas de bootstrap. Código: `src/qr/studies/e039_known_answers.py`.
- **Criterios:** los casos sin ventaja se aceptan en ≤ 5 % de los mundos (0 % si hay look-ahead); una ventaja estable con Sharpe neto 2 se acepta en ≥ 80 %; el PSR da 3,5-6,5 % de falsos positivos al 5 % y el IC de ΔSharpe da ≤ 5 % (nominal 2,5 %).
- **Predicción por caso:**
  - Ruido, beta apalancada ×1,5, mejor de 124 reglas al azar, costes que anulan la ventaja: rechazados, cumple.
  - Look-ahead de t+2 y normalización con toda la muestra: los caza la integridad. Sin ella, las estadísticas aceptarían el primero.
  - Ventaja de Sharpe 2: aceptada.
  - **Ventaja muerta** (Sharpe 4 los 5 primeros años, 0 los 10 siguientes): espero que **falle**, porque el veredicto no mira la estabilidad en el tiempo.
  - **Cola no vista** (Sharpe verdadero 0; −30 % cada 15 años de media): espero que **falle**, porque ninguna estadística ve un suceso que no está en la muestra.
- **Diagnóstico, sin criterio:** potencia con Sharpe verdadero de 0,5 a 2. Espero que con N = 124 haga falta ~1,5 para aceptar la mayoría de las veces.
- **Hueco ya visto al leer el código:** `run_idea` (la fábrica) no llama a `assert_no_lookahead`. Se corrige en esta misma rama.
- **Si algo falla:** se informa. No se cambia el criterio del proyecto (DSR e IC) sin que lo decida fran.

### [039] Batería de casos de respuesta conocida — RESULTADO — 2026-12-24
Pre-registro en `10c64aa`. Tablas: [`reports/e039_known_answers.md`](reports/e039_known_answers.md). **N sigue en 124.**

| Caso | Respuesta correcta | Aceptada en | Criterio |
|---|---|---|---|
| Ruido; beta ×1,5; mejor de 124 al azar; costes que anulan la ventaja | rechazar | 0 % en los cuatro | ✓ |
| Look-ahead de t+2; normalización con toda la muestra | rechazar | 0 %; las caza la integridad | ✓ |
| Ventaja estable, Sharpe 2 | aceptar | 98 % | ✓ |
| **Ventaja muerta** (Sharpe 4 cinco años, 0 los diez siguientes) | rechazar | **40,5 %** | ✗ |
| **Cola no vista** (Sharpe verdadero 0) | rechazar | **34 %** | ✗ |

- **Acierta 7 de 9 casos.** Calibración correcta: 4,6 % de falsos positivos del PSR al 5 %; el IC de ΔSharpe declara ganadora el 1,75 % de las veces (nominal 2,5 %).
- **La integridad es imprescindible:** el look-ahead de t+2 supera las estadísticas en el 100 % de los mundos.
- **Fallo 1, ventaja muerta:** el veredicto resume 15 años en un número y no mira cuándo se ganó. Hasta ahora se ha mirado a mano (p. ej. en [037], 2024+ por separado).
- **Fallo 2, cola no vista:** no se arregla con más estadística sobre la misma muestra. Afecta a cualquier venta de opciones: exige un escenario de estrés impuesto, no estimado.
- **Potencia (diagnóstico), con N = 124 y 15 años:**

| Sharpe neto verdadero | 0,5 | 0,75 | 1,0 | 1,25 | 1,5 | 2,0 |
|---|---|---|---|---|---|---|
| Aceptada | 0,5 % | 7,5 % | 26 % | 55 % | 78,5 % | 98 % |

- **Lectura:** el filtro casi no deja pasar suerte, a costa de rechazar 3 de cada 4 ventajas con Sharpe verdadero 1. "NO PASA" significa "no demostrado", no "no funciona". Vale para señales largo/corto poco correlacionadas con el mercado; para una regla larga en SPY la comparación pareada tiene otra potencia.
- **Arreglado:** (1) `run_idea` pasa ahora la puerta de integridad antes de calcular nada, cortando también OHLC y tipos; las 8 estrategias registradas la superan con datos sintéticos, incluidas las 4 ya ejecutadas ([009]-[012]). (2) `assert_no_lookahead` usaba 5 cortes: una fuga de fin de mes se le escapaba el 79 % de las veces; con 60, el 7 %.
- **Límites:** mundos simulados con parámetros elegidos por mí; los dos porcentajes de fallo dependen de ellos. Los estudios fuera de la fábrica siguen sin puerta automática: dependen de que cada uno llame a la comprobación.
- **Predicciones:** acertadas las nueve; la potencia a Sharpe 1,5 salió como se esperaba.
- **Pendiente de fran (cambia el criterio, no se ha tocado):** añadir al veredicto una comprobación de estabilidad, por ejemplo exigir Sharpe > 0 en el último tercio de la muestra, y un estrés obligatorio para estrategias que vendan opciones.

### [041] Requisito nuevo del criterio: Sharpe positivo en el último tercio — DECISIÓN — 2026-12-25
- **Decisión de fran:** es obligatorio para las próximas estrategias. Los veredictos anteriores no se recalculan. El desplome simulado para venta de opciones, propuesto a la vez, **no** es obligatorio: fran no lo ha confirmado.
- **Definición:** Sharpe > 0 en el último tercio de las observaciones del periodo evaluado, con retornos netos de costes y en exceso de rf. Sin variación (todo en caja) no pasa. Se suma a DSR ≥ 0,95 y al IC de ΔSharpe > 0. Código: `qr.validation.report`.
- **Medida, con los mismos mundos de [039]. Predicción antes de ejecutar:** la ventaja muerta bajará de 40,5 % a ~20 %, no a 5 %, porque una ventaja nula acaba en positivo la mitad de las veces. La venta de colas apenas cambiará. La ventaja real de Sharpe 1 o más perderá menos de 2 puntos.
- N no cambia: es un criterio, no una prueba. El ID [040] lo usa el put credit spread.

### [041] Resultado de la medida — 2026-12-25
- **Ventaja muerta: de 40,5 % a 27,5 % aceptada.** Ayuda, pero no lo resuelve (esperaba ~20 %; límite 5 %): sin ventaja, el último tercio sale positivo casi la mitad de las veces, y más si el Sharpe total ya es alto.
- **Coste nulo en potencia:** la aceptación de ventajas reales no cambia en ningún Sharpe de 0,5 a 2. La venta de colas sigue en 34 %.

### [042] Requisito nuevo del criterio: desplome simulado al vender opciones — DECISIÓN — 2026-12-25
- **Decisión de fran:** obligatorio para las estrategias que vendan opciones. Los veredictos anteriores no se recalculan. El escenario y el umbral concretos los he fijado yo sin conocer el resultado del put credit spread. [040] ya estaba calculado con el desplome de su propio pre-registro y se juzga con ese; esta definición vale para lo siguiente.
- **Escenario:** un día con el subyacente en −20 % de golpe (S&P 500, 19-oct-1987: −20,5 %), añadido a la muestra aunque ya tenga caídas. Riesgo definido: las estructuras abiertas pasan del valor de la víspera a su pérdida máxima, más el coste de cierre si se cierran antes de vencer (en [040], cerrar un spread muy dentro de dinero a bid/ask llegó al 111 % del riesgo en octubre de 2008). Sin riesgo definido: revalorar con −20 % y la IV en el mayor de 80 % o la vigente. Se coloca el día de mayor pérdida sobre el patrimonio; el benchmark pierde 20 % × su exposición.
- **Umbral:** con la serie modificada deben seguir cumpliéndose DSR ≥ 0,95 e IC de ΔSharpe > 0.
- **Código:** `validate(..., sells_options=True, crash_loss=...)`; sin `crash_loss` lanza error.
- **Medida, predicción antes de ejecutar:** la venta de colas sin ventaja bajará de 34 % a menos de 5 %. Caso nuevo de control: una prima de verdad con riesgo definido (Sharpe verdadero ~1,5) debe seguir aceptándose en ≥ 50 %.
- **Límite:** supone un solo desplome por muestra. No mide su frecuencia real, que no se conoce.

### [042] Resultado de la medida — 2026-12-25
Tablas: [`reports/e039_known_answers.md`](reports/e039_known_answers.md) (incluye [041] y [042]; las originales de [039], en el historial de git).
- **Venta de colas sin ventaja: de 34 % a 0 % aceptada.** Punto ciego cerrado para el escenario supuesto (−30 % de la estrategia).
- **Coste real, y mi predicción falló:** la prima de verdad (Sharpe verdadero ~1,5) se acepta en el 39,5 %, no en ≥ 50 %. Sin el desplome, el DSR ya la dejaba en 72 % como mucho. El requisito rechaza cerca de la mitad de las ventas de opciones buenas que antes habrían pasado. No se ajusta el umbral para que cuadre.
- **Balance:** la batería acierta 8 de 10 casos. Quedan la ventaja muerta (27,5 %) y la prima real (39,5 %).
- N sigue igual: son criterios, no pruebas de estrategias.
