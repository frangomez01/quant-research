# [043] Comprar cada año la ganadora del S&P 500 del año anterior

Compras del 1998-01-02 al 2026-01-02, datos hasta el 2026-12-24. En dólares, dividendos incluidos, 10 pb por lado y mínimo de 1 $ por orden. Sin impuestos salvo donde se dice.

**Veredicto: DESCARTADA (NO PASA).** El capital final supera a SPY, pero depende de uno o dos años y por el camino se pierde casi el 99 %.

| | 1.000 $ se convierten en | CAGR | Vol. anual | Sharpe | MaxDD | Peor año |
|---|---|---|---|---|---|---|
| Ganadora (043a) | 31.357 $ | 12,6 % | 77 % | 0,43 | −98,7 % | −82 % |
| Las 10 mejores (043b) | 36.648 $ | 13,2 % | 25 % | 0,56 | −73 % | −52 % |
| SPY | 12.454 $ | 9,1 % | 17 % | 0,49 | −55 % | −34 % |

Sharpe calculado con un dato por año. 043b está inflada en los primeros años (ver Datos).

![Curvas](figures/e043_ganadora_anual.png)

## Criterio
| | DSR (N = 128), mínimo 0,95 | ΔSharpe frente a SPY, IC95 % | Sharpe último tercio | |
|---|---|---|---|---|
| 043a | 0,35 | −0,06 [−0,54; 0,24] | 1,37 | NO PASA |
| 043b | 0,62 | +0,07 [−0,24; 0,35] | 0,98 | NO PASA |

## De qué depende el resultado
- Hasta el final de 2023 los 1.000 $ eran **2.563 $** frente a 7.675 $ de SPY. Los tres años siguientes (Nvidia, Palantir, Western Digital) multiplican por 12.
- Sin el mejor año (Dell en 1998, +249 %): 2.403 $. Sin los dos mejores: 837 $. Sin el peor (Nvidia en 2002, −82 %): 209.146 $.
- Ventanas de 10 años: gana a SPY en 8 de 20 y pierde dinero en 11 de 20. Las 8 son las últimas, que comparten casi los mismos años.
- Año a año gana a SPY 17 de 29 veces. Pierde más del 50 % en 5.
- Frente a 10.000 carteras de una acción al azar al año: percentil 82 en CAGR y 80 en Sharpe. No se distingue del azar.
- Tras impuestos (escala española de 2025, aproximado): 11.614 $ frente a 10.161 $ de SPY. Vender cada año adelanta el pago.
- De cierre de año a cierre de año, en vez de la primera sesión: 34.623 $. Con Sandisk como ganadora de 2025 en vez de Western Digital: 41.521 $. El veredicto no cambia.

## Año a año
La tabla completa está en [`e043_anual.csv`](e043_anual.csv); según el año de inicio, en [`e043_por_inicio.csv`](e043_por_inicio.csv).

| Año | Se compra | Ganadora | SPY | Capital | Capital en SPY |
|---|---|---|---|---|---|
| 1998 | DELL\* | +249 % | +28 % | 3.482 $ | 1.276 $ |
| 1999 | DELL\* | +39 % | +19 % | 4.847 $ | 1.525 $ |
| 2000 | QCOM | −60 % | −10 % | 1.912 $ | 1.365 $ |
| 2001 | DYN\* | −55 % | −9 % | 868 $ | 1.240 $ |
| 2002 | NVDA | −82 % | −20 % | 158 $ | 993 $ |
| 2003 | PVN\* | +79 % | +24 % | 280 $ | 1.232 $ |
| 2004 | AV\* | +33 % | +10 % | 370 $ | 1.358 $ |
| 2005 | ADSK | +14 % | +7 % | 420 $ | 1.456 $ |
| 2006 | VLO | −7 % | +14 % | 387 $ | 1.654 $ |
| 2007 | ATI | −4 % | +4 % | 369 $ | 1.727 $ |
| 2008 | NOV | −64 % | −34 % | 130 $ | 1.134 $ |
| 2009 | FDO\* | +9 % | +25 % | 139 $ | 1.415 $ |
| 2010 | XL\* | +22 % | +14 % | 167 $ | 1.618 $ |
| 2011 | NFLX | −60 % | +2 % | 66 $ | 1.657 $ |
| 2012 | COG\* | +31 % | +17 % | 85 $ | 1.941 $ |
| 2013 | PHM | +9 % | +28 % | 90 $ | 2.480 $ |
| 2014 | NFLX | −4 % | +14 % | 85 $ | 2.839 $ |
| 2015 | LUV | −1 % | −0 % | 82 $ | 2.835 $ |
| 2016 | NFLX | +16 % | +14 % | 93 $ | 3.245 $ |
| 2017 | NVDA | +96 % | +22 % | 179 $ | 3.948 $ |
| 2018 | NRG | +32 % | −5 % | 234 $ | 3.745 $ |
| 2019 | AMD | +161 % | +32 % | 609 $ | 4.955 $ |
| 2020 | AMD | +88 % | +16 % | 1.143 $ | 5.729 $ |
| 2021 | TSLA | +64 % | +31 % | 1.876 $ | 7.520 $ |
| 2022 | DVN | +38 % | −19 % | 2.580 $ | 6.092 $ |
| 2023 | OXY | −0 % | +26 % | 2.563 $ | 7.676 $ |
| 2024 | NVDA | +187 % | +25 % | 7.346 $ | 9.617 $ |
| 2025 | PLTR | +123 % | +18 % | 16.366 $ | 11.370 $ |
| 2026 | WDC | +92 % | +10 % | 31.357 $ | 12.454 $ |

\* Rentabilidad publicada, no calculada con Yahoo.

## Datos
- **Miembros:** `index-constitution` 2.1.0. Le faltan salidas antiguas y a algunas empresas les pone 1976 como fecha de entrada (First Solar figura en 2007 y entró en 2009; EP es hoy otra empresa). Por eso la ganadora no se toma del cálculo sin más.
- **Ganadora:** contrastada con la lista de S&P Dow Jones de las 50 mayores subidas anuales, 1980-2022 ([Visual Capitalist](https://www.visualcapitalist.com/top-sp-500-stocks-by-annual-returns/)), con un [backtest externo con deslistadas](https://rich2fire.com/tools/sp500-momentum-backtest/top-5-concentrated-winners) y con prensa ([2004](https://money.cnn.com/2004/12/22/markets/yir04_topstocks/index.htm), [2008](https://money.cnn.com/2008/12/31/markets/SP500_year_end/index.htm?postversion=2008123117), [2011](https://stateimpact.npr.org/pennsylvania/2012/01/03/cabot-finishes-2011-as-sps-top-performer)). Nueve años se fijan por fuente publicada: 1997, 1998, 2000, 2002, 2003, 2007, 2008, 2009 y 2011. La fuente externa da Reebok en 2000; manda la de S&P (Dynegy). La más débil es 2002 (Providian): solo la da la fuente externa, y Forbes la confirma en parte.
- **Ocho años sin precio en Yahoo** (Dell ×2, Dynegy, Providian, Avaya, Family Dollar, XL, Cabot): rentabilidad de cierre a cierre de año de 1stock1.com o de la fuente externa. Dynegy, sin dividendos. En esos años la curva se interpola, así que la caída máxima real pudo ser mayor.
- **2025:** Sandisk subió más, pero cotiza desde febrero de 2025 y no tiene el año completo que exige la regla.
- **043b y el control al azar** solo usan empresas con precio en Yahoo (alrededor de la mitad de las 500 hasta 2005, 492 en 2025). Faltan sobre todo las que desaparecieron: están sesgados al alza.
- **Divisa:** en dólares. Para quien invierte en euros cambia la rentabilidad de las dos por igual, no la comparación.
