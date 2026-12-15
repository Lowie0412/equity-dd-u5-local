# Corrida 4: pico de memoria de 15 GB (hallazgo)

`scripts/medir_todo.py` midio un pico de **15.02 GB** (12.21 GB en uso al final) en un equipo de 15.9 GB, contra una estimacion de menos de 2 GB. El modelo INT4 pesa 1.004 GB, asi que no se explicaba.

**Causa:** cada agente nuevo creaba su propia copia de `LLMPipeline` y las copias anteriores no se liberaban. Las pruebas construyen un agente por caso y por repeticion, asi que la memoria crecia con cada una.

**Arreglo:** una sola copia del modelo por proceso, guardada en un diccionario (ruta, dispositivo) en `src/llm_local.py`.

**Verificacion:** repetir `python scripts/medir_todo.py` y comparar pico y latencia contra esta corrida (pico 15.02 GB, mediana 17.33 s por solicitud).

## Resultado tras el arreglo
Pico de memoria del proceso: **2.51 GB** (antes 15.02 GB), sobre 15.9 GB de RAM. Latencia por solicitud: 6.25, 6.21 y 6.24 s (mediana 6.24 s; antes 17.33 s y, en una corrida previa, 25.52 s). Mediana por llamada al modelo: 5.04 s. Primera solicitud (con carga del modelo): 16.26 s. 9 de 9 casos, reproducibilidad con hashes iguales y 2/5 contra 0/5 fugas se mantienen.
