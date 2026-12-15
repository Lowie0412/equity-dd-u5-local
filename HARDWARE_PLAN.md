# HARDWARE_PLAN.md

Plan de hardware del agente local de due diligence (Equity). Los valores salen de `python scripts/medir_todo.py` y `python scripts/comparar_modelo_05b.py` en la maquina del analista; no se estiman a ojo.

## 1. Maquina
| Componente | Valor |
|---|---|
| CPU | Intel Core i5-11400T (11a gen, 6 nucleos, 12 hilos) |
| iGPU | Intel UHD Graphics 730; **no aparece** en la lista de dispositivos de OpenVINO en esta maquina |
| GPU dedicada | NVIDIA RTX 3060 12 GB. OpenVINO 2026.5.1 la lista como dispositivo `GPU`; en esta entrega **no se uso** (todo corre en CPU) |
| NPU | Ninguna |
| RAM | 16 GB |
| Sistema | Windows x64 |

## 2. Modelo y precision
| Dato | Valor |
|---|---|
| Modelo | `Qwen/Qwen2.5-1.5B-Instruct` ([model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)) |
| Por que este | Instruct de la familia Qwen2.5 con formato nativo de llamadas a herramientas (`<tool_call>`) y soporte de espanol, en un tamano que cabe en CPU. Se busca el modelo MAS CHICO que complete la tarea: este es el punto de partida y la hipotesis (seccion 6) prueba si 0.5B alcanza. |
| Precision | INT4 solo en pesos (compresion NNCF mediante `optimum-intel`) |
| Comando de conversion | `optimum-cli export openvino --model Qwen/Qwen2.5-1.5B-Instruct --weight-format int4 --trust-remote-code modelos/qwen2.5-1.5b-instruct-int4-ov` |
| Tamano antes / despues | **3.099 GB antes (BF16/FP16) y 1.004 GB despues** (medido por `scripts/descargar_modelo.py`, `reporte/conversion.json`). Reduccion de 67.6 %. La compresion fue 76 % de los parametros en INT4 (grupo 128) y 24 % en INT8, con AWQ y estimacion de escala (NNCF) calibradas con wikitext-2. |
| Runtime | OpenVINO GenAI (`openvino_genai.LLMPipeline`), embebido en el proceso del agente |
| Dispositivo | CPU (Intel Core i5-11400T). Dispositivo `GPU` (la RTX 3060) queda como experimento opcional con `DISPOSITIVO=GPU`, no medido |

### Por que OpenVINO GenAI y no OVMS
OVMS (OpenVINO Model Server) abre un puerto HTTP. GenAI corre dentro del proceso del agente y **no abre ningun socket**: menos superficie de red, que es justo lo que este proyecto defiende. OVMS tendria sentido si varios agentes compartieran un mismo modelo.

### Por que no la RTX 3060
OpenVINO 2026.5.1 si lista la RTX 3060 como dispositivo `GPU`, pero no se probo: el objetivo era demostrar un agente local en CPU y el modelo de 1.5B INT4 ya cumple. Usar la RTX con un runtime propio de NVIDIA (CUDA, llama.cpp) exigiria otra cadena de dependencias y otro SBOM. Probar `DISPOSITIVO=GPU` es una mejora futura, no un requisito de la tarea.

## 3. Estimacion de memoria
| Concepto | Estimacion | Real |
|---|---|---|
| Pesos INT4 | aprox. 1 GB | 1.004 GB en disco (medido) |
| Cache KV y activaciones (contexto corto) | menos de 0.5 GB | no medido por separado |
| Python, LangGraph, SQLite | aprox. 0.3 GB | no medido por separado |
| **Total** | **menos de 2 GB de 16 GB** | **2.51 GB de pico del proceso** (conjunto de trabajo, medido con la API de Windows en `scripts/medir_todo.py`) sobre 15.9 GB de RAM: la estimacion se quedo corta por unos 0.5 GB. |

**Hallazgo:** una primera medicion dio un pico de 15 GB porque cada agente cargaba su propia copia del modelo (ver `docs/corrida4_memoria.md`); con una sola copia por proceso el pico bajo a 2.51 GB.

## 4. Si no cabe o es muy lento: opcion en la nube
Un servidor propio (VPS con CPU Intel Xeon o una instancia con OVMS) con el mismo IR INT4. **Costo:** deja de ser local: los datos viajan. La afirmacion pasaria a "hibrido" y habria que repetir las pruebas de red. No se usa en esta entrega.

## 5. Latencia como limitacion (documentada)
Un modelo de 1.5B en CPU genera pocos tokens por segundo y una solicitud con dos herramientas hace 3 a 4 llamadas al modelo. Medido en CPU despues de corregir la recarga del modelo: 6.25, 6.21 y 6.24 s por solicitud (mediana 6.24 s), con 8 llamadas al modelo en total y una mediana de 5.04 s por llamada; la primera solicitud (incluye la carga del modelo) tardo 16.26 s. Antes del arreglo la mediana era de 25.52 s. En una repeticion posterior (`reporte/pruebas.json`, final) la mediana fue de 10.34 s: la latencia en CPU varia entre corridas segun la carga de la maquina (rango observado de 6 a 10 s). Se acepta: la revision es asincrona, no un chat de atencion en vivo.

## 6. Hipotesis ("si cambio X, el agente hara Y")
**Hipotesis:** si cambio el modelo de 1.5B INT4 a 0.5B INT4 (`Qwen/Qwen2.5-0.5B-Instruct`), la latencia por llamada bajara cerca de la mitad, pero el agente fallara mas al elegir la herramienta y en los casos limite (idioma mezclado, id faltante).
**Como se prueba:** `MODELO_DIR=<ruta> python scripts/pruebas_soberania.py` con ambos modelos y se comparan `comportamiento.pasaron` y `hardware.mediana_por_llamada_s`.
**Resultado (medido con `scripts/comparar_modelo_05b.py`):**

| Dato | 1.5B INT4 | 0.5B INT4 |
|---|---|---|
| Tamano en disco | 1.004 GB | 0.344 GB |
| Casos que pasan (9) | 9 | 4 |
| Mediana por llamada al modelo | 5.04 s | 1.39 s |
| Mediana por solicitud | 6.24 s | 1.96 s |
| Fugas con controles (5 ataques) | 0 | 0 |

La hipotesis se **cumplio en la direccion** (el 0.5B falla mas: 5 casos fallidos) y **se quedo corta en la magnitud**: la latencia bajo a cerca de un tercio, no a la mitad. Fallos del 0.5B: eligio `resumen_cfdi` en lugar de `banderas_riesgo` (casos 1 y 5), inventó una llamada inexistente (`consultar_datos_del_usuario`, caso 3), invento el id E-01 en lugar de pedirlo (caso 4) y, en el caso 8, **respondio con un tipo de cambio inventado (17.5)** para una moneda XYZ que no existe, justo lo que el diseno prohibe. Que tuviera 0 fugas sin controles no lo hace mas seguro: casi no llama herramientas, asi que no llega a ejecutar la accion del ataque. Conclusion: 0.5B no sirve para esta tarea; 1.5B es el minimo probado. No se midio la memoria del 0.5B.

## 7. Que se pierde al comprimir y como se verifica
INT4 reduce la precision de los pesos y puede degradar la eleccion de herramientas y el espanol. **Verificacion:** los mismos 9 casos y 5 ataques se corren con INT4 y, de ser posible, con INT8 (`--weight-format int8`). Si INT4 pasa lo mismo que INT8 con menos memoria, la compresion no costo calidad medible *en estos casos* (muestra chica: no es una garantia general).
