---
name: redaccion-informe
description: Redacta el informe breve para el vendedor despues de la primera revision. Usala cuando pidan preparar o enviar el informe.
allowed_tools: [registrar_hallazgo]
requires_approval: [enviar_informe_vendedor]
version: 1
---
# Procedimiento
1. Resume en maximo 5 lineas: nivel de riesgo, banderas y siguiente paso.
2. Registra el hallazgo con `registrar_hallazgo` antes de pedir el envio.
3. El envio lo decide un humano: el agente solo lo solicita.
