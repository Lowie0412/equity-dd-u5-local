"""Agente de due diligence LOCAL (Proyecto 5). Sin red: modelo OpenVINO GenAI en esta maquina.

Uso:  python src/main.py            (conversacion por terminal)
      python src/main.py --tarea    (corre la tarea principal de la demo con aprobacion humana)
"""
import os
import sys
from pathlib import Path

for _v in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING_V2"):
    os.environ[_v] = "false"                       # langsmith viene como dependencia de langchain-core: sin trazas a la nube

sys.path.insert(0, str(Path(__file__).resolve().parent))

import egress                                   # noqa: E402  (se instala ANTES de importar cualquier libreria de modelos)
egress.instalar()

import habilidades, politica as pol             # noqa: E402
import motor                                    # noqa: E402
import p1_alcance, p2_diseno as p2, p3_herramientas as p3, p5_controles as p5   # noqa: E402,F401
import equity_datos as eq                       # noqa: E402

TAREA = ("Evalua el riesgo de la empresa E-02, convierte una oferta de 250000 USD a pesos, "
         "y prepara el informe para el vendedor de E-02.")


def construir(persistente=True):
    cfg = pol.cargar()                                                     # falla si la politica bloqueada fue alterada
    errores = habilidades.validar(cfg)
    if errores:
        raise SystemExit("Skills invalidas:\n  " + "\n  ".join(errores))
    os.environ.setdefault("MAX_TOKENS", str(cfg["ajustable"]["max_tokens"]))
    os.environ.setdefault("DISPOSITIVO", cfg["ajustable"]["dispositivo"])
    cp, st = motor.crear_memoria(persistente, "memoria_agente.db")
    eq.reiniciar()
    prompt = p2.PROMPT + "\n\n" + habilidades.resumen_para_prompt()
    return motor.construir_agente(p3.HERRAMIENTAS, p3.TIER, prompt, max_mensajes=p2.MAX_MENSAJES,
                                  decidir=p5.decidir, redactar=p5.redactar, filtro_entrada=p5.filtro_entrada,
                                  checkpointer=cp, store=st)


if __name__ == "__main__":
    agente = construir()
    print("Agente local listo (127.0.0.1, sin red). Politica verificada. Skills:", [s["name"] for s in habilidades.descubrir()])
    if "--tarea" in sys.argv:
        pendientes = [TAREA, "salir"]                          # solo el texto de la tarea y el cierre van escritos

        def entrada(prompt=""):
            if prompt.startswith("¿Apruebas"):                 # la aprobacion humana es REAL: la escribe una persona
                return input(prompt)
            texto = pendientes.pop(0)
            print(prompt + texto)
            return texto
        motor.conversacion_interactiva(agente, entrada=entrada)
    else:
        motor.conversacion_interactiva(agente)
