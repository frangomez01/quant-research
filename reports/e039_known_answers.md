# [039] Batería de respuesta conocida

200 mundos simulados por caso, 15 años diarios, N = 124. Porcentaje de mundos en que cada parte da el visto bueno.

| Caso | Correcto | Integridad | DSR ≥ 0,95 | Último tercio > 0 | Aguanta desplome (solo opciones) | IC ΔSharpe > 0 | **Aceptada** | Límite | ¿Acierta? |
|---|---|---|---|---|---|---|---|---|---|
| ruido | rechazar | 100.0 % | 0.0 % | 69.5 % | — | 1.0 % | **0.0 %** | ≤ 5.0 % | sí |
| beta_apalancada | rechazar | 100.0 % | 0.0 % | 86.5 % | — | 5.0 % | **0.0 %** | ≤ 5.0 % | sí |
| seleccion_sobre_ruido | rechazar | 100.0 % | 0.0 % | 90.0 % | — | 3.0 % | **0.0 %** | ≤ 5.0 % | sí |
| ventaja_real_sharpe_2 | aceptar | 100.0 % | 100.0 % | 100.0 % | — | 98.0 % | **98.0 %** | ≥ 80.0 % | sí |
| ventaja_muerta | rechazar | 100.0 % | 66.0 % | 47.0 % | — | 45.5 % | **27.5 %** | ≤ 5.0 % | **NO** |
| look_ahead_t+2 | rechazar | 0.0 % | 100.0 % | 100.0 % | — | 100.0 % | **0.0 %** | ≤ 0.0 % | sí |
| normalizacion_muestra_completa | rechazar | 0.0 % | 0.0 % | 79.0 % | — | 0.0 % | **0.0 %** | ≤ 0.0 % | sí |
| costes_anulan_ventaja | rechazar | 100.0 % | 0.0 % | 55.5 % | — | 0.0 % | **0.0 %** | ≤ 5.0 % | sí |
| cola_no_vista | rechazar | 100.0 % | 35.5 % | 69.5 % | 0.0 % | 34.0 % | **0.0 %** | ≤ 5.0 % | sí |
| prima_real_riesgo_definido | aceptar | 100.0 % | 72.0 % | 100.0 % | 39.5 % | 77.5 % | **39.5 %** | ≥ 50.0 % | **NO** |

## Potencia: ventaja real según su Sharpe neto verdadero

| Sharpe verdadero | PSR ≥ 0,95 (equivale a N = 1) | DSR ≥ 0,95 (N = 124) | Último tercio > 0 | IC ΔSharpe > 0 | Aceptada |
|---|---|---|---|---|---|
| 0.5 | 60.0 % | 0.5 % | 82.5 % | 3.0 % | **0.5 %** |
| 0.75 | 92.0 % | 12.0 % | 98.0 % | 17.5 % | **7.5 %** |
| 1.0 | 99.5 % | 37.0 % | 100.0 % | 33.5 % | **26.0 %** |
| 1.25 | 100.0 % | 73.5 % | 100.0 % | 61.5 % | **55.0 %** |
| 1.5 | 100.0 % | 93.5 % | 100.0 % | 80.5 % | **78.5 %** |
| 2.0 | 100.0 % | 100.0 % | 100.0 % | 98.0 % | **98.0 %** |

## Calibración bajo la nula

- psr_falsos_positivos_5%: 0.046
- psr_falsos_positivos_1%: 0.015
- psr_media_p: 0.5022
- delta_gana_2.5%: 0.0175
- delta_pierde_2.5%: 0.03
- cumple: True
