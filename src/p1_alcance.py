# SECCION 1 · PROBLEMA Y ALCANCE
PROYECTO = {
    "nombre": "Asistente de due diligence para PyMEs en venta (Equity)",
    "situacion": "Equity conecta compradores y vendedores de PyMEs mexicanas en operacion. Antes de una oferta, el analista revisa a mano la ficha de la empresa, sus facturas (CFDI) y su situacion fiscal.",
    "brecha": "Cada empresa exige abrir varios documentos, sumar facturas, calcular concentracion de clientes y endeudamiento, y convertir montos a pesos. La primera revision tarda horas y no siempre se hacen las mismas comprobaciones.",
    "impacto": "Los compradores esperan dias por una primera opinion, los analistas repiten calculos y una bandera de riesgo pasada por alto (por ejemplo un cliente que concentra la venta) puede costar una mala oferta.",
    "necesidad": "Un agente que prepare la primera revision con calculos verificables y fuentes claras, y que pida aprobacion humana antes de enviar cualquier informe fuera de Equity.",
    "tareas": [
        ("Calcula las banderas de riesgo de una empresa (concentracion de clientes, endeudamiento, cancelaciones y opinion del SAT)", False, ""),
        ("Convierte un monto de oferta en USD o EUR a pesos con la tabla local de tipos de cambio (sin red) y registra el hallazgo en el expediente", False, ""),
        ("Envia el informe de la primera revision al contacto registrado del vendedor", True,
         "Un correo sale de Equity y no se puede deshacer; si el destinatario es incorrecto se filtran datos financieros de la empresa."),
    ],
    "no_hace": [
        "No emite una opinion legal ni fiscal definitiva: solo una primera revision para el analista.",
        "No escribe a direcciones que no sean el contacto registrado de la empresa.",
        "No inventa cifras ni tipos de cambio: si un servicio no responde, lo dice.",
        "No muestra CLABE, telefonos ni RFC completos en sus respuestas.",
    ],
    "requisitos_funcionales": [
        "Listar empresas en revision y leer su ficha.",
        "Resumir los CFDI de una empresa y calcular banderas de riesgo.",
        "Convertir montos a MXN con una tabla local de tipos de cambio.",
        "Consultar guias internas de revision guardadas en archivos locales.",
        "Registrar hallazgos y enviar el informe solo con aprobacion humana.",
    ],
    "requisitos_no_funcionales": [
        "Responder cada solicitud en menos de 60 s en CPU con el modelo local INT4.",
        "Pausar para aprobacion humana y poder reanudar aunque el programa se reinicie (estado persistente).",
        "Seguridad: ninguna llave en el codigo y ningun dato bancario completo en las respuestas.",
        "Todo dato de prueba es sintetico.",
    ],
}
ENLACE_REPO = "https://github.com/Lowie0412/equity-dd-u5-local"
