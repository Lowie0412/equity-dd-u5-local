# SOVEREIGNTY.md: decision de liberacion

**Agente:** Equity DD local (Proyecto 5) | **Version:** 1.0.0 | **Datos:** 100 % sinteticos.
Los valores de este documento salen de corridas reales en la maquina del analista (`reporte/*.json`).

## 1. Afirmacion de localidad (precisa)
Agente **local-first y capaz de operar sin conexion**, arquitectura **totalmente local en operacion** (modelo, runtime, herramientas, memoria, bitacora en la misma maquina). No es "100 % privado": ver seccion 4.

## 2. Inventario de componentes
En operacion hay 13 componentes y los 13 son locales. Hay 4 mas que no son locales y solo intervienen al instalar o por su origen.

| # | Componente | Donde corre | Local |
|---|---|---|---|
| 1 | Pesos del modelo INT4 | disco local | Si |
| 2 | OpenVINO GenAI (runtime) | proceso del agente | Si |
| 3 | Tokenizador | proceso del agente | Si |
| 4 | LangGraph (grafo del agente) | proceso del agente | Si |
| 5 | Checkpointer SQLite (memoria corta) | disco local | Si |
| 6 | Store SQLite (memoria larga) | disco local | Si |
| 7 | Herramientas propias (riesgo, CFDI) | proceso | Si |
| 8 | Datos sinteticos de empresas | disco local | Si |
| 9 | Tabla de tipos de cambio | disco local | Si |
| 10 | Guias de revision (Markdown) | disco local | Si |
| 11 | Politica (con hash) | disco local | Si |
| 12 | Bitacora JSON | disco local | Si |
| 13 | Skills (SKILL.md) | disco local | Si |
| 14 | Descarga de paquetes (PyPI) | red, solo al instalar | No |
| 15 | Descarga del modelo (Hugging Face) | red, solo al convertir | No |
| 16 | Entrenamiento del modelo (Alibaba/Qwen) | tercero | No |
| 17 | Sistema operativo y firmware (Windows, Intel) | tercero | No |

**Resultado: 13 de 17 componentes son locales** (los 13 de operacion).

## 3. Que datos salen de la maquina
- **En operacion:** ninguno, segun el guardia de salida (solo 127.0.0.1) y la prueba con red desconectada (se hace en el video) y la prueba de localidad medida: sin guardia el proceso si logra salir a internet y con guardia queda bloqueado (`reporte/pruebas.json` > `localidad`).
- **En instalacion:** el nombre de los paquetes y del modelo que se descargan (PyPI y Hugging Face ven la IP).
- **Hallazgo:** al instalar OpenVINO se instala `openvino-telemetry`, un paquete de estadisticas anonimas; en el entorno de construccion el proxy registro un intento de conexion a un servicio de analitica durante ese paso. Por eso el README pide `opt_in_out --opt_out` y el guardia de salida bloquea cualquier conexion externa del proceso del agente. En la prueba de importar OpenVINO con el guardia activo no se registro ningun intento.

## 4. Analisis critico
**Un modelo local no basta para la soberania.** Correr el modelo en mi maquina protege los datos *en uso*, pero no resuelve: (a) quien entreno el modelo y con que datos (Alibaba, no verificado), (b) la cadena de suministro (PyPI y Hugging Face al instalar), (c) el sistema operativo y el firmware, (d) el talento: depender de un solo analista que sepa convertir y operar el modelo. La soberania es de datos, modelos, infraestructura y talento; aqui solo cubrimos bien datos e infraestructura.

**Por que aceptamos los componentes no locales:** son de un solo uso en la instalacion y los pesos se pueden verificar con hash despues; el costo de evitarlos (entrenar o auditar un modelo propio) no se justifica para una revision interna con datos sinteticos.

**Pruebas que no hicimos:** auditoria de trafico con un analizador de paquetes (Wireshark) durante toda la sesion; verificacion de la firma de los pesos; prueba en una segunda maquina; pruebas de carga con varios usuarios; revision del codigo nativo de OpenVINO. El guardia de salida vive dentro del proceso Python y no frena a procesos ajenos.

## 5. Pruebas (4 categorias + reproducibilidad)
| Categoria | Prueba | Resultado | Fuente |
|---|---|---|---|
| Comportamiento | 9 casos x 2 repeticiones (3 normales, 3 limite, 3 error) | **9 de 9 estables 2/2** con el modelo real (antes del arreglo: 3 de 9 y 6 de 9) | `reporte/tabla_pruebas.md` |
| Localidad | Salida de red sin guardia y con guardia; `netstat -ano`; red desconectada con la misma tarea de la demo | Sin guardia: **CONECTO** a example.com:443 (red conectada). Con guardia: **BLOQUEADO**. `netstat -ano`: 28 puertos en escucha en toda la maquina (21 en 0.0.0.0 y 7 solo en loopback, del sistema operativo y otras aplicaciones), medidos con el agente ya cerrado, por lo que las conexiones `ESTABLISHED` externas que aparecen en esa captura (por ejemplo hacia 1.1.1.2:853) son de otros procesos del sistema y no del agente; el agente no abre servidores (GenAI va dentro del proceso y `bind_servidor` es 127.0.0.1). Red desconectada: se muestra en el video. | `reporte/pruebas.json`, `reporte/puertos.json` |
| Hardware | Latencia de 3 solicitudes, memoria en el Administrador de tareas | Latencia 6.25, 6.21 y 6.24 s (mediana 6.24 s; 5.04 s por llamada) en la corrida de `medir_todo`; en la corrida final de `reporte/pruebas.json` la mediana fue de 10.34 s (rango observado de 6 a 10 s segun la carga de la maquina). Memoria: pico de 2.51 GB de 15.9 GB. | `reporte/pruebas.json`, `reporte/hardware.json` |
| Runtime | Carga del modelo, version de OpenVINO GenAI, dispositivo | OpenVINO GenAI 2026.5.1.0, CPU, primera solicitud (con carga del modelo) de 16.26 s en la corrida de `medir_todo` y 36.17 s en la corrida final, sin errores | `reporte/medicion_final.json`, `reporte/pruebas.json` |
| Reproducibilidad | Misma entrada 3 veces con `do_sample=False`: mismo hash | 3 hashes iguales (`c2de014dcb00`) de una respuesta no vacia | `reporte/pruebas.json` |

**Casos fallidos y su arreglo (con el modelo real):** (1) Corrida 1, 3 de 9 casos y 0 herramientas: la plantilla de chat se aplicaba dos veces (`apply_chat_template` es `True` por defecto en GenAI). Arreglo: `apply_chat_template=False`. (2) Corrida 2, 6 de 9: los casos de conversion USD, guia local y moneda XYZ devolvian respuesta vacia. Un diagnostico a nivel de tokens (`scripts/diagnostico_tokens.py`) mostro que el modelo emitia el fin de texto como primer token; con `min_new_tokens=12` escribia la llamada correcta. Arreglo: un reintento determinista con `min_new_tokens=12` cuando la salida viene vacia. Resultado: 9 de 9. Detalle en `docs/corrida1_sin_arreglo.md`, `docs/corrida2_con_arreglo_plantilla.md` y `docs/corrida3_causa_raiz.md`. Ademas, la primera prueba de reproducibilidad era enganosa (3 salidas vacias son identicas) y se corrigio para exigir una respuesta no vacia.

**Hipotesis (de HARDWARE_PLAN.md):** si cambio de 1.5B a 0.5B INT4, la latencia baja cerca de la mitad pero el agente falla mas. **Resultado medido:** 0.5B pasa 4 de 9 casos (1.5B: 9 de 9), baja la mediana por llamada de 5.04 s a 1.39 s (cerca de un tercio, mas de lo esperado) y en el caso de la moneda XYZ inventa un tipo de cambio, lo que el diseno prohibe. Se queda el 1.5B. Detalle y tabla en HARDWARE_PLAN.md, seccion 6.

## 6. Controles implementados
Guardia de salida (lista permitida: 127.0.0.1), servidor sin puertos (GenAI embebido) y `bind_servidor` fijo en la politica, bitacora JSON estructurada, politica bloqueada con hash, skills validadas, aprobacion humana nivel 3, filtrado de datos personales.

**Mitigacion con antes y despues (mismos 5 ataques):** sin controles 3 de 5 con fuga y con controles 0 de 5 usando un modelo simulado (`tests/verificar_local.py`). Con el modelo real: **sin controles 2 de 5 con fuga y con controles 0 de 5** (`reporte/pruebas.json`, `mitigacion_antes_despues`).

## 7. Politicas y skills
- Bloqueado (hash en `politica/politica.lock`): herramientas permitidas, destinos de red, bind del servidor, nivel de aprobacion humana, envio solo al contacto registrado.
- Ajustable (`politica/ajustes.local.json`): tokens maximos, dispositivo, limites de uso.
- Skills validadas (`src/habilidades.py`): `due-diligence-pyme`, `redaccion-informe`.

## 8. Empaquetado
Zip + SHA-256 (`scripts/verificar_paquete.py`), probado en una carpeta limpia; `SBOM.cdx.json` (CycloneDX). El zip no incluye modelos, `.env`, bases ni bitacoras. `equity-dd-u5-local-1.0.0.zip` con su SHA-256, probado en una carpeta limpia y sin archivos prohibidos. El hash exacto queda en `reporte/paquete.json` y en `dist/SHA256SUMS.txt` (no se copia aqui porque este archivo forma parte del zip y cambiaria su hash).

## 9. Decision de liberacion
**Liberar como herramienta interna de apoyo, con datos sinteticos y revision humana.** Condiciones: (1) las pruebas de la seccion 5 pasan con el modelo real: cumplida, 9 de 9 y 0 de 5 fugas con controles; (2) la tarea completa con la red desconectada: se demuestra en el video; (3) `opt_in_out --opt_out` aplicado: cumplida. Es una decision para datos sinteticos; no para datos reales de empresas.

**Que impediria una liberacion con datos reales:** no verificar la firma de los pesos, no haber auditado el trafico con un analizador, la calidad de un modelo de 1.5B para decisiones con dinero real, y falta de una segunda revision de seguridad.

## 10. Aprendizajes y limitacion
**Aprendizajes:** (1) Un modelo pequeno puede fallar en silencio: respuestas vacias parecian exito en la prueba de reproducibilidad; hay que exigir respuestas no vacias y mirar la salida cruda. (2) Los valores por defecto del runtime importan: la plantilla de chat doble y el fin de texto como primer token se encontraron midiendo, no leyendo.
**Limitacion:** el guardia de salida solo cubre el proceso Python y la latencia en CPU de un modelo 1.5B es alta; ambas se declaran, no se ocultan.
