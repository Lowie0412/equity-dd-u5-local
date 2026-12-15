# Corrida 4: pico de memoria de 15 GB (hallazgo)

`scripts/medir_todo.py` midio un pico de **15.02 GB** (12.21 GB en uso al final) en un equipo de 15.9 GB, contra una estimacion de menos de 2 GB. El modelo INT4 pesa 1.004 GB, asi que no se explicaba.

**Causa:** cada agente nuevo creaba su propia copia de `LLMPipeline` y las copias anteriores no se liberaban. Las pruebas construyen un agente por caso y por repeticion, asi que la memoria crecia con cada una.

**Arreglo:** una sola copia del modelo por proceso, guardada en un diccionario (ruta, dispositivo) en `src/llm_local.py`.

**Verificacion:** repetir `python scripts/medir_todo.py` y comparar pico y latencia contra esta corrida (pico 15.02 GB, mediana 17.33 s por solicitud).
