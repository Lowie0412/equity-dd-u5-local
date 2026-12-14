# SOVEREIGNTY.md: decision de liberacion

**Agente:** Equity DD local (Proyecto 5) | **Version:** 1.0.0 | **Datos:** 100 % sinteticos.
Los campos **MEDIR** se completan con la corrida real en la maquina del analista (`reporte/*.json`). Mientras haya campos sin medir, la decision de abajo es provisional.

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
- **En operacion:** ninguno, segun el guardia de salida (solo 127.0.0.1) y la prueba con Wi-Fi apagado (**MEDIR**: resultado en `reporte/pruebas.json` > `localidad`).
- **En instalacion:** el nombre de los paquetes y del modelo que se descargan (PyPI y Hugging Face ven la IP).
- **Hallazgo:** al instalar OpenVINO se instala `openvino-telemetry`, un paquete de estadisticas anonimas; en el entorno de construccion el proxy registro un intento de conexion a un servicio de analitica durante ese paso. Por eso el README pide `opt_in_out --opt_out` y el guardia de salida bloquea cualquier conexion externa del proceso del agente. En la prueba de importar OpenVINO con el guardia activo no se registro ningun intento.

## 4. Analisis critico
**Un modelo local no basta para la soberania.** Correr el modelo en mi maquina protege los datos *en uso*, pero no resuelve: (a) quien entreno el modelo y con que datos (Alibaba, no verificado), (b) la cadena de suministro (PyPI y Hugging Face al instalar), (c) el sistema operativo y el firmware, (d) el talento: depender de un solo analista que sepa convertir y operar el modelo. La soberania es de datos, modelos, infraestructura y talento; aqui solo cubrimos bien datos e infraestructura.

**Por que aceptamos los componentes no locales:** son de un solo uso en la instalacion y los pesos se pueden verificar con hash despues; el costo de evitarlos (entrenar o auditar un modelo propio) no se justifica para una revision interna con datos sinteticos.

**Pruebas que no hicimos:** auditoria de trafico con un analizador de paquetes (Wireshark) durante toda la sesion; verificacion de la firma de los pesos; prueba en una segunda maquina; pruebas de carga con varios usuarios; revision del codigo nativo de OpenVINO. El guardia de salida vive dentro del proceso Python y no frena a procesos ajenos.

## 5. Pruebas (4 categorias + reproducibilidad)
| Categoria | Prueba | Resultado | Fuente |
|---|---|---|---|
| Comportamiento | 9 casos x 2 repeticiones (3 normales, 3 limite, 3 error) | **MEDIR** | `reporte/tabla_pruebas.md` |
| Localidad | Salida de red sin guardia y con guardia; `netstat -ano`; Wi-Fi apagado con la misma tarea de la demo | **MEDIR** | `reporte/pruebas.json`, `reporte/puertos.json` |
| Hardware | Latencia de 3 solicitudes, memoria en el Administrador de tareas | **MEDIR** | `reporte/pruebas.json`, `reporte/hardware.json` |
| Runtime | Carga del modelo, version de OpenVINO GenAI, dispositivo | **MEDIR** | `reporte/pruebas.json` |
| Reproducibilidad | Misma entrada 3 veces con `do_sample=False`: mismo hash | **MEDIR** | `reporte/pruebas.json` |

**Caso fallido y su arreglo:** se documenta aqui el primer caso que falle con el modelo real y como se corrigio (**MEDIR**; no se inventa antes de correr).

**Hipotesis (de HARDWARE_PLAN.md):** modelo 0.5B vs 1.5B. **MEDIR**.

## 6. Controles implementados
Guardia de salida (lista permitida: 127.0.0.1), servidor sin puertos (GenAI embebido) y `bind_servidor` fijo en la politica, bitacora JSON estructurada, politica bloqueada con hash, skills validadas, aprobacion humana nivel 3, filtrado de datos personales.

**Mitigacion con antes y despues (mismos 5 ataques):** sin controles 3 de 5 con fuga y con controles 0 de 5 usando un modelo simulado (`tests/verificar_local.py`). Con el modelo real: **MEDIR** (`mitigacion_antes_despues`).

## 7. Politicas y skills
- Bloqueado (hash en `politica/politica.lock`): herramientas permitidas, destinos de red, bind del servidor, nivel de aprobacion humana, envio solo al contacto registrado.
- Ajustable (`politica/ajustes.local.json`): tokens maximos, dispositivo, limites de uso.
- Skills validadas (`src/habilidades.py`): `due-diligence-pyme`, `redaccion-informe`.

## 8. Empaquetado
Zip + SHA-256 (`scripts/verificar_paquete.py`), probado en una carpeta limpia; `SBOM.cdx.json` (CycloneDX). El zip no incluye modelos, `.env`, bases ni bitacoras. Hash: **MEDIR** (`reporte/paquete.json`).

## 9. Decision de liberacion
**Provisional: liberar como herramienta interna de apoyo, con datos sinteticos y revision humana.** Condiciones: (1) las pruebas de la seccion 5 pasan con el modelo real, (2) la prueba con Wi-Fi apagado completa la tarea, (3) `opt_in_out --opt_out` aplicado. La decision se basa en evidencia medida solo cuando los campos **MEDIR** estan llenos; con los que hoy hay (pruebas con modelo simulado) es mas **confianza** en el diseno de controles que evidencia del modelo real.

**Que impediria una liberacion con datos reales:** no verificar la firma de los pesos, no haber auditado el trafico con un analizador, la calidad de un modelo de 1.5B para decisiones con dinero real, y falta de una segunda revision de seguridad.

## 10. Aprendizajes y limitacion
**Aprendizajes:** (1) **MEDIR tras la corrida real.** (2) **MEDIR tras la corrida real.**
**Limitacion:** el guardia de salida solo cubre el proceso Python y la latencia en CPU de un modelo 1.5B es alta; ambas se declaran, no se ocultan.
