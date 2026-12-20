"""Posicionamiento: COT (CFTC) y 13F (SEC) como variables de régimen y filtros de universo.

Previsto (ver ROADMAP):
- cot.py       Fase 3: descarga/limpieza COT y features de posición neta normalizada.
- f13.py       Fase 5: descarga 13F (edgartools) y altas / aumentos de convicción.

Regla de fechas (no negociable): toda serie se indexa por la fecha en que el dato
era público, no por la fecha a la que se refiere.
- COT: datos del martes, utilizables desde el viernes de publicación.
- 13F: desde la fecha de presentación en EDGAR (hasta 45 días tras el trimestre),
  nunca desde el cierre del trimestre.
No son señales de compra directas.
"""
