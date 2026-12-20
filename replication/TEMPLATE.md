# Ficha de replicación: <nombre de la estrategia>

Copiar este archivo como `replication/NNN_<nombre>.md`, rellenar las secciones 1-5 **antes** de descargar datos,
y commitear junto con la entrada de pre-registro en RESEARCH_LOG (`[NNN] ... — PRE-REGISTRO`).
Las secciones 6-8 se rellenan después de ejecutar.

## 1. Fuente
- Autor / cuenta / paper, enlace y fecha de consulta:
- Formato (reel, hilo, paper, repo):
- Lo que afirma, literal (periodo, datos, costes):

| Métrica anunciada | Valor |
|---|---|
| Win rate | |
| Profit factor | |
| Años rentables | |
| Otras (CAGR, Sharpe, DD…) | |

- **Lo que no publica** (marcar): CAGR · Sharpe · MaxDD · exposición · comparación con B&H · nº de operaciones · costes concretos · periodo fuera de muestra.

## 2. Reglas tal como se publican
Copiar las reglas sin interpretarlas.

## 3. Ambigüedades y decisiones
| Ambigüedad | Decisión | Por qué | Sensibilidad que se prueba |
|---|---|---|---|
| Horario ("hora del servidor") | GMT+2/+3 con horario de verano de EE. UU. | convención de brokers de CFD | ±1 h |
| Instrumento (índice / ETF / futuro / CFD) | | | escenario CFD con financiación rf + 2,5% |
| Indicador (sobre qué barras, ¿incluye la barra actual?) | | | |
| Ejecución (cierre, apertura siguiente, stop intradía) | | | ejecución retrasada como diagnóstico de look-ahead |
| Definición de "operación" para el win rate | | | contar de las dos formas si hay duda |

## 4. Hipótesis económica
- Quién pierde dinero al otro lado, o qué riesgo se cobra:
- Literatura a favor:
- Literatura que dice que desapareció tras publicarse:

## 5. Diseño pre-registrado
- Periodo de reproducción (el anunciado, sin entrar en el holdout del proyecto):
- Periodo fuera de muestra previo:
- Costes por lado (y ×2, ×3, CFD):
- Parrilla de sensibilidad (solo vecinos del parámetro publicado):
- Otros mercados:
- N que se suma al contador global:
- **Criterio de reproducción:** win rate ±5 pp y PF ±0,25.
- **Veredicto:**
  - *Candidata a paper:* DSR ≥ 0,95 e IC95% ΔSharpe vs B&H > 0 en el periodo completo; PF > 1 con costes ×2; Sharpe > B&H en el periodo previo y en el de reproducción; ≥ 2/3 de la parrilla bate a B&H; 5 mejores operaciones < 50% del beneficio.
  - *Descartar:* Sharpe ≤ B&H en los dos periodos, o PF ≤ 1 con costes ×1.
  - *Seguir investigando:* el resto.
- Predicción (qué espero y por qué):

## 6. Resultado: anunciado vs reproducido vs fuera de muestra
| | Anunciado | Reproducido | Previo | Completo |
|---|---|---|---|---|
| Win rate | | | | |
| PF | | | | |
| Años rentables | | | | |
| Nº operaciones / retorno medio neto | | | | |
| CAGR (B&H, B&H a igual exposición) | | | | |
| Sharpe (B&H) | | | | |
| Sortino | | | | |
| MaxDD y duración (B&H) | | | | |
| Exposición | | | | |

ΔSharpe vs B&H [IC95%], DSR (N global y N + celdas), concentración (top 5, mejor año), costes ×2/×3/CFD,
mapa de calor de la parrilla, otros mercados.

## 7. Si no reproduce: por qué
Instrumento, horario, costes, definición de operación, periodo. Cuantificar cada explicación.

## 8. Veredicto
**descartar / seguir investigando / candidata a paper trading** — razón en una línea.

---
Herramientas: `qr.replication.trades` (operaciones → retornos diarios, win rate, PF, años, exposición),
`qr.replication.report` (informe por periodo, parrilla, veredicto), `qr.replication.data` (descarga y holdout).
Ejemplo completo: `src/qr/studies/e016_replication.py`.
