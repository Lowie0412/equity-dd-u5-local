# Equity DD local (Proyecto 5): agente de due diligence que corre en tu maquina

Agente de primera revision de PyMEs en venta (Equity) que usa un **modelo de lenguaje local** (Qwen2.5-1.5B-Instruct INT4 con OpenVINO GenAI). No usa llaves, cuentas ni servicios en linea para operar. Todos los datos son **sinteticos** (empresas, RFC, CLABE y facturas inventadas).

**Afirmacion de localidad (precisa):** el agente es *local-first y capaz de operar sin conexion*: el modelo, las herramientas, la memoria y la bitacora viven en esta maquina y una vez instalado funciona con la red desconectada. **No** afirmamos "100 % privado": ver [SOVEREIGNTY.md](SOVEREIGNTY.md) para lo que si sale de la maquina (solo en la instalacion) y lo que no probamos.

**Video de la demostracion (5 a 8 min):** [video/Video_U5_Intel.mp4](video/Video_U5_Intel.mp4) y en YouTube (no listado): https://youtu.be/tEyD2IFrvds. La demo se ejecuta con `video/demo.ps1`. El video dura 7:45 y esta reproducido a 1.17x (lo indica una etiqueta en pantalla).

Documentos: [HARDWARE_PLAN.md](HARDWARE_PLAN.md) | [SOVEREIGNTY.md](SOVEREIGNTY.md) | [RIESGOS.md](RIESGOS.md) | [SBOM.cdx.json](SBOM.cdx.json)

## Requisitos
- Windows 10/11 x64 (probado en Intel Core i5-11400T, 16 GB RAM), Python 3.10 a 3.13.
- Espacio libre: aprox. 6 GB temporales para convertir el modelo (despues el modelo INT4 ocupa aprox. 1 GB).

## Instalacion (desde cero, copia y pega)
```powershell
git clone https://github.com/Lowie0412/equity-dd-u5-local
cd equity-dd-u5-local
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy env_example .env
opt_in_out --opt_out
```
> `.env` es opcional: el agente no necesita llaves. Los modelos **no** estan en el repositorio. `opt_in_out --opt_out` desactiva la telemetria de OpenVINO (`openvino-telemetry`, ver SOVEREIGNTY.md).

### Obtener el modelo (una sola vez, con internet)
```powershell
pip install -r requirements-conversion.txt
python scripts/descargar_modelo.py
```
Descarga `Qwen/Qwen2.5-1.5B-Instruct` de Hugging Face y lo convierte a INT4 en `modelos/qwen2.5-1.5b-instruct-int4-ov/` (comando `optimum-cli export openvino ... --weight-format int4`). Escribe `reporte/conversion.json` con el tamano antes y despues. **Despues de este paso se puede apagar el Wi-Fi.**

## Verificar la instalacion (sin modelo, 5 segundos)
```powershell
python tests/verificar_local.py
```
Debe terminar con `RESULTADO: TODO OK` (politica con hash, skills validas, guardia de salida, bitacora JSON, 9 casos y 5 ataques con un modelo simulado).

## Correr el agente
```powershell
python src/main.py            # conversacion
python src/main.py --tarea    # tarea principal de la demo (con aprobacion humana)
```
Tarea principal: *"Evalua el riesgo de la empresa E-02, convierte una oferta de 250000 USD a pesos, y prepara el informe para el vendedor de E-02."* El envio del informe (nivel 3) **espera tu aprobacion**.

## Pruebas de soberania (con el modelo real)
```powershell
python scripts/medir_hardware.py        # reporte/hardware.json
python scripts/pruebas_soberania.py     # reporte/pruebas.json y reporte/tabla_pruebas.md
python scripts/puertos.py               # netstat: puertos en escucha, reporte/puertos.json
python scripts/sbom.py                  # SBOM.cdx.json
python scripts/verificar_paquete.py     # zip + SHA-256 + pruebas en carpeta limpia
```
Para la prueba "red desconectada": ejecutar `python src/main.py --tarea` con la red desconectada (cable LAN o Wi-Fi) y comprobar que termina.

## Estructura
```
src/        motor LangGraph, modelo local (llm_local.py), guardia de salida (egress.py), bitacora JSON, politica, skills
politica/   politica.json (seccion bloqueada con hash en politica.lock + seccion ajustable)
skills/     SKILL.md de cada habilidad (divulgacion progresiva)
datos/      datos sinteticos, tabla local de tipos de cambio y guias
scripts/    conversion del modelo, pruebas de soberania, puertos, SBOM, empaquetado
tests/      pruebas sin modelo (modelo simulado)
reporte/    evidencias generadas (JSON y tablas)
logs/       auditoria.jsonl (generado, no se versiona)
```

## Controles de soberania (resumen)
- **Guardia de salida** (`src/egress.py`): el proceso solo puede conectarse a 127.0.0.1; cada intento queda en la bitacora.
- **Sin servidor:** OpenVINO GenAI corre dentro del proceso; la politica fija `bind_servidor = 127.0.0.1` por si se agrega uno.
- **Bitacora JSON** (`logs/auditoria.jsonl`): fecha, evento, herramienta, destino, permitido; CLABE y RFC enmascarados.
- **Politica como configuracion:** lo bloqueado no se cambia sin romper el hash; lo ajustable se cambia en `politica/ajustes.local.json`.
- **Aprobacion humana** para enviar informes y filtrado de datos personales antes de que el modelo los lea.

## Capturas de respaldo
Tres capturas de la demo (Administrador de tareas, red desconectada y `netstat`) estan en `docs/capturas/`; la tabla de pruebas esta en `reporte/tabla_pruebas.md`.

## Licencias y modelo
Codigo del curso. El modelo Qwen2.5-1.5B-Instruct tiene su propia licencia (ver su model card). El repositorio **no** incluye pesos, `.env`, bases ni bitacoras con datos.
