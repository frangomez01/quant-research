# Fichas de estrategias con opciones — [007]

Pre-registradas el 2026-12-20 (RESEARCH_LOG [007]), antes de ver ningún resultado del proxy.
Una ficha ejecutada no se edita: los cambios van en ficha nueva con id nuevo y N sube.

| id | Estrategia | Proxy Cboe | Evidencia previa | Lo que se cobra |
|---|---|---|---|---|
| [007a](007a_put_spread.md) | Put spread vendido SPY, 20Δ/5Δ, mensual | PUT | **Media-alta** (VRP documentada; proxy imperfecto) | VRP + prima de riesgo de renta variable |
| [007b](007b_covered_call.md) | Covered call SPY 30Δ, mensual | BXMD | **Media** (fuerte en datos, discutida en interpretación) | Prima de renta variable + VRP de la call |
| [007c](007c_iron_condor.md) | Iron condor SPY 20Δ/5Δ, mensual | CNDR | **Débil** (índice a mid, pocos estudios independientes) | VRP de ambas colas |
| [007d](007d_collar.md) | Collar SPY 95/110 | CLL | **Débil o negativa** como fuente de retorno | Nada: paga VRP en la put. Es seguro, no alpha |
| [007e](007e_put_spread_vrp.md) | 007a solo si VIX > vol realizada 21d | PUT + VIX | **Débil** (timing de VRP sin base sólida) | Igual que 007a, en teoría mejor elegido |

Descartada: **calendar spreads** (largo vencimiento lejano, corto el cercano). No hay índice ni
estudio a nivel índice que la respalde; la evidencia de estructura temporal de IV (Vasquez 2017,
JFQA) es de sección cruzada en acciones individuales y no se traslada. Además no se puede
probar sin histórico de cadenas. Se reconsidera cuando tengamos ≥ 12 meses de cadenas propias de IBKR.

## Reglas comunes

**Subyacente de ejecución:** SPY (opciones americanas, entrega física). Los índices proxy son SPX
(europeas, liquidación en efectivo contra la SOQ). Diferencias que el proxy NO ve: asignación
anticipada (sobre todo calls cortas antes del ex-dividendo de SPY, que cae justo tras el
vencimiento trimestral de mar/jun/sep/dic), riesgo de pin el viernes y el 0,09% de comisión del ETF.
Para capital pequeño, XSP (mini-SPX, 1/10 de SPX, europeo, efectivo) evita la asignación; a
cambio tiene spreads relativos más anchos. Se medirá en paper antes de elegir.

**Calendario:** mismo que los índices. Roll el tercer viernes de cada mes, a las 11:30-12:00 ET
(17:30-18:00 en España). Vencimiento: el mensual estándar siguiente (~28-35 DTE). Se cierra la
posición vieja el mismo viernes por la mañana (no se deja vencer: SPY es físico) y se abre la nueva.
Primer roll: **viernes 15-ene-2027** (vencimiento 19-feb-2027).

**Delta:** la `modelGreeks.delta` de IBKR en el momento de entrar. Se elige el strike con delta
más cercana al objetivo, como hace Cboe.

**Costes (nunca mid):**
- Entrada y salida al precio natural: vender al bid, comprar al ask, pata a pata.
- Comisión IBKR Pro: 0,65 USD/contrato (prima ≥ 0,10), 0,50 (0,05-0,10), 0,25 (< 0,05); mínimo
  1 USD por orden; más OCC 0,025 y tasas regulatorias. ([IBKR](https://www.interactivebrokers.com/en/pricing/commissions-options.php?re=amer+))
- En el proxy: 1 pb del nocional por pata y transacción (base) y 3 pb (estrés), ida y vuelta.
  Con SPY a ~600 USD, 1 pb = 0,06 USD/acción: unas 2 veces el semispread típico de una opción
  mensual líquida de SPY más la comisión. Se verificará con las capturas de IBKR (ver abajo).

**Tamaño:** pérdida máxima de cada estrategia ≤ 5% de la cuenta paper. Sin apalancamiento en
covered call y collar (100 acciones por contrato: ~60k USD de nocional por unidad).

## Cómo se prueba

1. **Proxy (ahora):** `python scripts/e007_options_proxy.py --download`. Índice Cboe con costes
   encima vs SPY buy & hold, meses 1993-2023 (holdout 2024+ sellado). Criterios en RESEARCH_LOG [007].
2. **Calibración de costes (desde ya, a diario):** capturas de la cadena SPY con IBKR
   (`qr.broker.chains`), vencimientos hasta 60 DTE y strikes ±15%. Medir el semispread real de
   las patas 5Δ, 20Δ y 30Δ. Si la mediana supera el supuesto de 1 pb, se repite el proxy con el coste medido.
   Pendiente en el módulo: hoy `fetch_chain` coge los n PRIMEROS vencimientos (SPY tiene
   vencimientos diarios) y ±3%; hay que elegir los mensuales estándar y ampliar a ±15%.
3. **Paper (solo las que pasen la puerta del proxy):** cada roll, captura de cadena, simulación de
   la entrada a precio natural, y orden combo en la cuenta paper (permitido por fran, solo paper).
   Diario: crédito natural, crédito mid (solo como referencia de slippage), fill de paper,
   P&L al cierre y retorno del índice proxy ese mismo mes (tracking error).
4. **Qué puede y qué no puede decir el paper:** 3-6 meses son 3-6 observaciones mensuales.
   Eso **no** dice nada del edge (haría falta décadas); sirve para comprobar ejecución, costes y
   que la estrategia sigue al proxy. La decisión sobre edge sale del proxy, no del paper.
