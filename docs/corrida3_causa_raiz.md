# Corrida 3: causa raiz de las respuestas vacias (casos 2, 3 y 8)

`scripts/diagnostico_tokens.py` (reporte/diagnostico_tokens.txt) mostro a nivel de tokens:

| Variante | Caso 2 (USD) | Caso 3 (guia) | Caso 8 (XYZ) |
|---|---|---|---|
| A. Voraz, 8 herramientas | 1 token: fin de texto (151645) | 1 token: fin de texto | 1 token: fin de texto |
| B. Voraz, sin fin de texto en los primeros 12 tokens | llamada correcta a valor_en_mxn | llamada correcta a buscar_guia_local | llamada correcta a valor_en_mxn con XYZ |
| C. Muestreo T=0.3 | fin de texto | fin de texto | fin de texto |
| D. Voraz, una sola herramienta | llamada correcta | fin de texto | llamada correcta |

**Causa raiz:** el modelo (1.5B, INT4) elige terminar de inmediato como primer token; no es un problema del analizador ni de la plantilla. El reintento con la misma decodificacion repetia lo mismo y el muestreo tampoco ayudo.

**Arreglo:** si la salida esta vacia, un reintento determinista con `min_new_tokens=12`, que impide terminar en los primeros tokens. Con eso el modelo escribe la llamada que ya "queria" hacer. Es reproducible (sin muestreo) y la primera pasada no cambia.

**Limitacion:** es una mitigacion del comportamiento de un modelo pequeno; cada reintento cuesta una llamada mas (unos 10 s en CPU).
