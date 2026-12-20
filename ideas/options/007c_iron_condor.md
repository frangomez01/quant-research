# [007c] Iron condor en SPY, 20Δ / 5Δ mensual

**Evidencia previa: débil.** Es la estrategia favorita de la divulgación retail y la que menos
respaldo independiente tiene.

## Hipótesis económica
Vender VRP en las dos colas: put 20Δ y call 20Δ cortas, protegidas con alas 5Δ. Si la VRP existe
en ambos lados, se cobra el doble con riesgo acotado. Problema: la VRP del S&P se concentra en
las **puts** (el skew: los inversores pagan por protegerse de caídas, no de subidas). La call
20Δ apenas tiene prima de riesgo y, en un mercado con deriva positiva, se pierde con ella en los
rallies. A priori, el lado call añade varianza sin añadir mucho retorno esperado.

## Reglas exactas
- **Subyacente:** SPY. Entrada el tercer viernes, 11:30-12:00 ET, vencimiento mensual estándar siguiente.
- **Cortas:** put delta ≈ -0,20 y call delta ≈ +0,20. **Largas:** put ≈ -0,05 y call ≈ +0,05. Igual que CNDR.
- **Gestión:** ninguna intramensual. Cierre el viernes de vencimiento por la mañana.
  Recompra anticipada de la call corta si está ITM antes de un ex-dividendo (como en 007b).
- **Tamaño:** pérdida máxima (anchura mayor − crédito) ≤ 5% de la cuenta.
- La comparación natural es 007c vs 007a: ¿el lado call aporta algo? Se informa, sin contar como prueba nueva.

## Costes
Cuatro patas: cuatro semispreads al abrir y cuatro al cerrar. Las alas 5Δ tienen primas de
céntimos: el spread relativo es enorme y la comisión mínima pesa. Proxy: 4 patas × 2 × 1 pb (base) /
3 pb (estrés) × 1,7 (nocional SPX por unidad del índice, porque CNDR guarda 10 veces la pérdida
máxima en T-bills). Con estrés: ~2,4% anual de coste. Es la estrategia más sensible a costes.

## Riesgo de cola y drawdown según la literatura (proxy CNDR)
- Black y Szado (2016): vol de CNDR 7,23% anual (1986-2015).
- Cboe: peor caída de pico a valle de CNDR 19% (BFLY 47,1%, S&P 51%), ~35 años.
- **Ojo:** CNDR guarda 10 veces la pérdida máxima en T-bills: ~90% del índice es liquidez. Su
  drawdown bajo es sobre todo efecto de ese desapalancamiento, no de la estrategia. Por eso e007
  informa también el MaxDD a igual volatilidad que B&H.
- **Ojo 2:** CNDR valora las opciones con la **media de bid y ask** antes de las 11:00 ET (mid),
  justo lo que nuestras reglas prohíben. El índice bruto es optimista por construcción.
- Las cifras de CNDR solo las publica Cboe (parte interesada). No he encontrado estudio académico independiente.

## Fidelidad del proxy: **media**
Mismas deltas y calendario; distinto apalancamiento (corregido vía nocional), precio a mid (corregido vía costes).

## Predicción (pre-registrada)
- Primario: **NO PASA**. Sharpe por debajo de B&H.
- Puerta a paper: **NO PASA** (ΔSharpe < 0 con costes de estrés).

## Fuentes
- [Cboe: BFLY y CNDR](https://www.cboe.com/insights/posts/benchmark-indices-series-volatility-management-with-cboes-bfly-and-cndr-indices/)
- [Metodología CNDR (deltas, colateral 10×, precio a mid)](https://cdn.cboe.com/resources/indices/governance/CNDR_Methodology.pdf)
- [Cboe: estudio de Black y Szado (2016)](https://ir.cboe.com/news/news-details/2016/Study-Analyzes-Performance-of-CBOE-SP-500-SPX-Options-Selling-Indexes-02-23-2016/default.aspx)
