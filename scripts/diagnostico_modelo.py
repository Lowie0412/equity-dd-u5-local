"""Muestra la salida CRUDA del modelo para los casos que fallan (2, 3 y 8). Sin red.
    python scripts/diagnostico_modelo.py
Guarda reporte/diagnostico_modelo.txt (datos sinteticos, sin llaves).
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import egress                                                  # noqa: E402
egress.instalar()
os.environ["DEBUG_MODELO"] = "1"
import llm_local, p2_diseno as p2, p3_herramientas as p3        # noqa: E402
from langchain_core.messages import HumanMessage, SystemMessage  # noqa: E402

modelo = llm_local.crear_llm_local().bind_tools(p3.HERRAMIENTAS)
lineas = []
for entrada in ["Un comprador ofrece 250000 USD por E-03, cuanto son en pesos con la tabla local?",
                "Busca en las guias como interpretar la concentracion de clientes",
                "Convierte 5000 XYZ a pesos",
                "Evalua el riesgo de la empresa E-03"]:
    r = modelo.invoke([SystemMessage(p2.PROMPT), HumanMessage(entrada)])
    m = llm_local.METRICAS[-1]
    lineas += [f"ENTRADA: {entrada}", f"CRUDO: {m['salida_cruda']!r}", f"LLAMADAS: {r.tool_calls}", f"TEXTO: {r.content!r}", f"REINTENTO: {m['reintento']}", ""]
(RAIZ / "reporte").mkdir(exist_ok=True)
(RAIZ / "reporte" / "diagnostico_modelo.txt").write_text("\n".join(lineas), encoding="utf-8")
print("\n".join(lineas))
