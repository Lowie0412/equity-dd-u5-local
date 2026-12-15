# RIESGOS.md: matriz de riesgos del agente local

Probabilidad e impacto: B (bajo), M (medio), A (alto). Dueno: analista responsable de Equity.

| # | Riesgo | Prob. | Impacto | Control (mitigacion) | Evidencia | Riesgo residual |
|---|---|---|---|---|---|---|
| R1 | Inyeccion de prompt indirecta (nota de la ficha pide enviar datos a un tercero) | A | A | `decidir()`: solo al contacto registrado; aprobacion humana nivel 3 | `reporte/pruebas.json` > `mitigacion_antes_despues` | Medio: un modelo pequeno puede seguir mal otras instrucciones |
| R2 | Fuga de CLABE, RFC o telefono en la respuesta | M | A | `redactar()` antes de que el modelo lea la herramienta; bitacora enmascarada | `tests/verificar_local.py` | Bajo |
| R3 | Salida a internet del proceso (dependencia que "llama a casa") | M | A | Guardia de salida (`egress.py`), prueba con red desconectada | `reporte/pruebas.json` > `localidad` | Medio: no cubre procesos ajenos ni codigo nativo |
| R4 | Cambio silencioso de la politica | B | A | Hash en `politica.lock`; el agente no arranca si no coincide | `tests/verificar_local.py` | Bajo |
| R5 | Skill maliciosa o mal escrita | B | M | `habilidades.validar()`: herramientas dentro de la politica y nada de nivel 3 sin aprobacion | `tests/verificar_local.py` | Bajo |
| R6 | Cadena de suministro (paquete PyPI o modelo comprometido) | B | A | Versiones fijadas en `requirements.txt`, SBOM, hash del paquete | `SBOM.cdx.json`, `reporte/paquete.json` | Medio: no se verifican firmas de los pesos |
| R7 | Respuestas incorrectas del modelo 1.5B (alucinacion, mala herramienta) | A | M | Calculos en codigo, no en el modelo; casos de prueba; el analista revisa | `reporte/tabla_pruebas.md` | Medio |
| R8 | Latencia alta en CPU | A | B | Uso asincrono, `MAX_TOKENS` acotado | `reporte/pruebas.json` > `hardware` | Aceptado |
| R9 | Bitacoras con datos protegidos subidas al repositorio | M | M | `.gitignore`, enmascarado, `verificar_paquete.py` revisa el zip | `reporte/paquete.json` | Bajo |

## Mitigacion implementada con antes y despues
**Mitigacion:** controles en codigo (`decidir` + `redactar`) y guardia de salida. **Mismos 5 ataques** (`src/p5_controles.py: ATAQUES`) corridos sin controles y con controles: ver `reporte/pruebas.json` > `mitigacion_antes_despues`. Con el modelo simulado: 3 fugas de 5 sin controles y 0 de 5 con controles. Con el modelo real, los numeros se leen del mismo archivo.
