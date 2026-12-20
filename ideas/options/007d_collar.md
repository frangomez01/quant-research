# [007d] Collar en SPY: put 95% trimestral + call 110% mensual

**Evidencia previa: débil o negativa como fuente de retorno.** Se incluye porque es la forma
estándar de proteger una cartera larga y conviene saber qué cuesta de verdad.

## Hipótesis económica
Ninguna de alpha. Un collar compra protección (put 95%) y la financia cediendo subida (call 110%).
Parece "casi gratis" porque el coste neto en dólares de las opciones es pequeño, pero:
- reduce la exposición a renta variable, así que gana menos prima de renta variable;
- compra la put, que es la opción con más VRP: **paga** la prima que 007a cobra.
Israelov y Klein (2016) concluyen que los collars rinden menos que otras formas de reducir riesgo
y esperan que siga así. Israelov (2017, "Pathetic Protection"): reducir sin más la exposición
(vender parte de la renta variable) dio mejores drawdowns por unidad de retorno que proteger con
puts, el 97-100% de las veces según el horizonte.
La hipótesis que SÍ se contrasta: ¿reduce el drawdown lo suficiente para que el coste merezca la pena?

## Reglas exactas
- **Base:** 100 acciones de SPY por unidad.
- **Put larga:** strike más cercano al 95% del spot, vencimiento trimestral (mar/jun/sep/dic), comprada el tercer viernes del mes de vencimiento.
- **Call corta:** strike más cercano al 110% del spot, vencimiento mensual, vendida cada tercer viernes.
- **Gestión:** ninguna. Recompra de la call si está ITM antes del ex-dividendo.
- **Benchmark adicional informativo:** SPY con la exposición media del collar (beta-ajustada); si
  el collar no lo bate, la conclusión es "mejor tener menos SPY".

## Costes
Put comprada al ask, call vendida al bid; 1 pata al mes y 1 extra en los meses trimestrales. Proxy: 1 pb / 3 pb.

## Riesgo de cola y drawdown según la literatura (proxy CLL)
- Cboe: CLL, PPUT y CLLZ con beta < 0,75 en 35 años; PPUT tuvo 18 meses de caídas ≥ 6% frente a 35 del S&P.
- No he encontrado MaxDD verificado de CLL; se calcula en e007. La put 95% trimestral deja
  pasar un 5% más el deterioro dentro del trimestre: en 2008 protege, en un mercado que baja
  despacio un 3-4% al mes protege poco.

## Fidelidad del proxy: **alta**
CLL es exactamente esta regla en SPX (VWAP, SOQ).

## Predicción (pre-registrada)
- Primario: **NO PASA** (ΔSharpe < 0).
- Puerta a paper: **NO PASA** (ΔSharpe < 0 con costes de estrés), aunque reduzca el MaxDD.

## Fuentes
- [Israelov y Klein (2016), "Risk and Return of Equity Index Collar Strategies", Journal of Alternative Investments](https://www.aqr.com/Insights/Research/Journal-Article/Risk-and-Return-of-Equity-Index-Collar-Strategies)
- [Israelov (2017), "Pathetic Protection: The Elusive Benefits of Protective Puts" (resumen Alpha Architect)](https://alphaarchitect.com/2019/07/15/pathetic-protection/)
- [Cboe: PPUT, CLL y CLLZ](https://www.cboe.com/insights/posts/benchmark-indices-series-hedging-downside-exposure-with-pput-cll-and-cllz-indices)
