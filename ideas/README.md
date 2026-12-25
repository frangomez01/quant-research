# Fichas de idea (pre-registro)

1. Copia `_template.yaml` a `NNN_nombre.yaml` con un id nuevo.
2. Rellénala ANTES de mirar ningún resultado. Máximo 4 configuraciones; si hay más de una, `walk_forward` es obligatorio.
3. `git add ideas/NNN_nombre.yaml && git commit` — el runner se niega a ejecutar fichas sin commitear o modificadas.
4. `python scripts/run_idea.py ideas/NNN_nombre.yaml`
   Antes de calcular nada comprueba que la estrategia no usa datos futuros (precios, OHLC y tipos cortados en 60 fechas); si los usa, se para sin mostrar resultados.
5. `git add ideas/trials.csv && git commit` para registrar la prueba.
6. `python scripts/run_idea.py --ranking` para ver todas las ideas ordenadas por DSR.

Una ficha ejecutada no se edita: si quieres cambiar algo, ficha nueva con id nuevo (y N sube).
`trials.csv` es el registro de pruebas: de ahí sale el N global del Deflated Sharpe.

Las fichas de estrategias con opciones ([007]) están en `ideas/options/` en Markdown: no las ejecuta el runner, sino `scripts/e007_options_proxy.py`.
