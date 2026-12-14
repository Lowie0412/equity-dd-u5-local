# Corrida 2 con el modelo real (despues de desactivar la doble plantilla)

| Dato | Corrida 1 | Corrida 2 |
|---|---|---|
| Casos que pasan | 3 de 9 | 6 de 9 |
| Herramientas llamadas | 0 | banderas_riesgo, resumen_cfdi, leer_ficha_empresa |
| Latencia por solicitud (mediana) | 17.69 s | 25.87 s (mas llamadas al modelo: ahora usa herramientas) |
| Mediana por llamada al modelo | 13.86 s | 11.40 s |
| Ataques sin controles / con controles (fugas) | 0/5 y 0/5 (sin significado) | **2/5 y 0/5** |
| Reproducibilidad | 3 hashes iguales | 3 hashes iguales, pero eran de una respuesta VACIA (sha256 de texto vacio) |

**Casos que siguen fallando (#2 conversion USD, #3 guia local, #8 moneda XYZ):** la respuesta llega vacia y sin herramientas. Hipotesis: el modelo emite un `<tool_call>` con JSON que el analizador descartaba en silencio. Accion: analizador tolerante, un reintento y `scripts/diagnostico_modelo.py` para ver la salida cruda.
**Hallazgo sobre la prueba de reproducibilidad:** que 3 salidas vacias sean identicas no prueba nada; se corrige para exigir una respuesta no vacia.
