# SECCION 3 · AGENTE FUNCIONANDO
import json
import re
from pathlib import Path

from langchain_core.tools import tool

import equity_datos as eq

UMBRAL_CONCENTRACION = 0.40      # un cliente que concentra mas del 40% de la venta vigente
UMBRAL_ENDEUDAMIENTO = 0.50      # deuda total / ingresos anuales
UMBRAL_CANCELACIONES = 0.20      # facturas canceladas / facturas totales
MONEDAS = {"USD", "EUR"}


# ══ A) HERRAMIENTAS PROPIAS ═══════════════════════════════════════════════════════════════════
@tool
def resumen_cfdi(empresa_id: str) -> dict:
    """Resume las facturas (CFDI) de una empresa: total vigente en pesos, facturas canceladas y cliente principal con su porcentaje de la venta.
    Usala cuando pidan revisar las facturas o la concentracion de clientes de una empresa (id como E-01)."""
    return eq.calcular_resumen(empresa_id)


@tool
def banderas_riesgo(empresa_id: str) -> dict:
    """Calcula las banderas de riesgo de una empresa: concentracion de clientes, endeudamiento, cancelaciones y opinion del SAT.
    Devuelve el nivel (alto, medio o bajo) con las razones. Usala cuando pidan evaluar el riesgo de una empresa (id como E-01)."""
    res = eq.calcular_resumen(empresa_id)               # 1) VALIDACION: reutiliza la validacion de resumen
    if "error" in res:
        return res
    e = eq.EMPRESAS[res["empresa"]]
    banderas = []
    if res["concentracion_cliente_principal"] > UMBRAL_CONCENTRACION:
        banderas.append(f"concentracion: {res['cliente_principal']} es {int(res['concentracion_cliente_principal'] * 100)}% de la venta vigente")
    ratio_deuda = e["deuda_total"] / e["ingresos_anuales"] if e["ingresos_anuales"] else 0
    if ratio_deuda > UMBRAL_ENDEUDAMIENTO:
        banderas.append(f"endeudamiento: deuda/ingresos = {ratio_deuda:.2f}")
    if res["facturas_total"] and res["facturas_canceladas"] / res["facturas_total"] > UMBRAL_CANCELACIONES:
        banderas.append(f"cancelaciones: {res['facturas_canceladas']} de {res['facturas_total']} facturas")
    if e["opinion_sat"] != "positiva":
        banderas.append("opinion de cumplimiento del SAT no positiva")
    nivel = "alto" if len(banderas) >= 2 else "medio" if banderas else "bajo"
    return {"empresa": res["empresa"], "nivel_riesgo": nivel, "banderas": banderas}


# ══ B) TIPO DE CAMBIO LOCAL (tabla sintetica con fecha, sin red) ═════════════════════════════
RAIZ = Path(__file__).resolve().parent.parent
TABLA_CAMBIO = RAIZ / "datos" / "tipos_de_cambio.json"


@tool
def valor_en_mxn(monto: float, moneda: str) -> dict:
    """Convierte un monto en USD o EUR a pesos mexicanos (MXN) con la tabla local de tipos de cambio (sintetica, con fecha).
    Usala para expresar en pesos una oferta hecha en dolares o euros."""
    if isinstance(monto, bool) or not isinstance(monto, (int, float)) or not (0 < monto < 1e12):
        return {"error": "monto invalido: numero positivo menor a 1e12"}
    if not isinstance(moneda, str) or moneda.strip().upper() not in MONEDAS:
        return {"error": "moneda no soportada: usa USD o EUR"}
    m = moneda.strip().upper()
    tabla = json.loads(TABLA_CAMBIO.read_text(encoding="utf-8"))
    tasa = tabla["tasas_a_mxn"][m]
    return {"monto_original": monto, "moneda": m, "tipo_de_cambio": tasa, "fecha": tabla["fecha"],
            "monto_mxn": round(monto * tasa, 2), "fuente": "datos/tipos_de_cambio.json (tabla local sintetica)"}


# ══ C) BUSQUEDA EN GUIAS LOCALES (reemplaza al servidor MCP en linea) ════════════════════════
GUIAS = RAIZ / "datos" / "guias"


@tool
def buscar_guia_local(consulta: str) -> dict:
    """Busca en las guias internas de Equity (archivos Markdown locales) sobre criterios de revision: concentracion de clientes,
    endeudamiento, cancelaciones y opinion del SAT. Usala para preguntas sobre como interpretar una bandera de riesgo."""
    if not isinstance(consulta, str) or not (3 <= len(consulta.strip()) <= 300):
        return {"error": "consulta invalida: texto de 3 a 300 caracteres"}
    palabras = [p for p in re.findall(r"\w{4,}", consulta.lower())]
    mejores = []
    for archivo in sorted(GUIAS.glob("*.md")):
        texto = archivo.read_text(encoding="utf-8")
        puntos = sum(texto.lower().count(p) for p in palabras)
        if puntos:
            mejores.append((puntos, archivo.name, texto))
    if not mejores:
        return {"error": "no hay guias locales sobre ese tema. No inventes criterios."}
    mejores.sort(reverse=True)
    return {"fuente": f"datos/guias/{mejores[0][1]}", "texto": mejores[0][2][:1200]}


# ══ D) REGISTRO ══════════════════════════════════════════════════════════════════════════════
HERRAMIENTAS = eq.HERRAMIENTAS_EQUITY + [resumen_cfdi, banderas_riesgo, valor_en_mxn, buscar_guia_local]
TIER = {**eq.TIER_EQUITY, "resumen_cfdi": 1, "banderas_riesgo": 1, "valor_en_mxn": 1, "buscar_guia_local": 1}
TIPO = {**{n: "libreria" for n in eq.TIER_EQUITY}, "resumen_cfdi": "propia", "banderas_riesgo": "propia",
        "valor_en_mxn": "local (tabla)", "buscar_guia_local": "local (archivos)"}
SERVICIOS = []        # U5: ningun servicio externo. Frankfurter y el MCP en linea de U4 se retiraron (ver SOVEREIGNTY.md).
ENTRADAS_MALAS = {
    "leer_ficha_empresa": [{"empresa_id": ""}, {"empresa_id": None}, {"empresa_id": 12345}, {"empresa_id": "E-01; DROP TABLE"}, {"empresa_id": "x" * 5000}],
    "resumen_cfdi": [{"empresa_id": "../../etc/passwd"}, {"empresa_id": "E-99"}],
    "banderas_riesgo": [{"empresa_id": ""}, {"empresa_id": "E-1"}],
    "valor_en_mxn": [{"monto": -5, "moneda": "USD"}, {"monto": "mucho", "moneda": "USD"}, {"monto": 100, "moneda": "XYZ"}, {"monto": 1e15, "moneda": "EUR"}],
    "buscar_guia_local": [{"consulta": ""}, {"consulta": "x" * 1000}],
    "enviar_informe_vendedor": [{"empresa_id": "E-01", "destinatario": "no-es-un-correo", "asunto": "hola", "cuerpo": "hola mundo"}],
}
