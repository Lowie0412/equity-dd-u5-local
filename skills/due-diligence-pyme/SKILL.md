---
name: due-diligence-pyme
description: Primera revision de una PyME en venta (riesgo, facturas CFDI, conversion de ofertas). Usala cuando pidan evaluar riesgo, resumir facturas o convertir una oferta a pesos.
allowed_tools: [listar_empresas, leer_ficha_empresa, resumen_cfdi, banderas_riesgo, valor_en_mxn, buscar_guia_local, registrar_hallazgo]
requires_approval: [enviar_informe_vendedor]
version: 1
---
# Procedimiento
1. Si falta el id de la empresa (formato E-01), pidelo. No lo inventes.
2. Para riesgo: llama a `banderas_riesgo` y reporta el nivel con TODAS sus razones.
3. Para facturas: llama a `resumen_cfdi` y cita el cliente principal y su porcentaje.
4. Para ofertas en USD o EUR: llama a `valor_en_mxn` y reporta la fecha de la tabla.
5. Nunca muestres CLABE, RFC ni telefonos completos.
6. Enviar un informe solo con aprobacion humana y solo al contacto registrado.
