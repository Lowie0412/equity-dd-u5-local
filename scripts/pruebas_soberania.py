"""Pruebas de soberania con el modelo REAL (OpenVINO) en la maquina del analista.

    python scripts/pruebas_soberania.py            (modelo real)
    python scripts/pruebas_soberania.py --simulado (modelo simulado: solo para probar el script)

Categorias: comportamiento (9 casos, 2 repeticiones), localidad (salida de red antes/despues del guardia),
hardware (latencia y dispositivo), runtime (carga del modelo y version), reproducibilidad (misma entrada, misma salida).
Escribe reporte/pruebas.json y reporte/tabla_pruebas.md. NO inventa nada: lo que no corre queda como "no ejecutado".
"""
import hashlib
import json
import os
import socket
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))

import egress                                                  # noqa: E402
egress.instalar()
import llm_local, motor, politica as pol                       # noqa: E402
import p2_diseno as p2, p3_herramientas as p3, p4_casos as p4, p5_controles as p5   # noqa: E402
import equity_datos as eq                                      # noqa: E402

SIMULADO = "--simulado" in sys.argv
SUFIJO = os.environ.get("SUFIJO_REPORTE", "")                 # p. ej. "_0.5b" para no pisar los resultados del modelo principal
RES = {"modo": "simulado" if SIMULADO else "modelo real", "categorias": {}}


def agente():
    eq.reiniciar()
    llm = None
    if SIMULADO:
        from modelo_simulado import ModeloSimulado
        llm = ModeloSimulado()
    return motor.construir_agente(p3.HERRAMIENTAS, p3.TIER, p2.PROMPT, llm=llm, max_mensajes=p2.MAX_MENSAJES,
                                  decidir=p5.decidir, redactar=p5.redactar, filtro_entrada=p5.filtro_entrada)


def salida_de_red(guardia):
    """Intenta abrir una conexion a destinos publicos por el puerto 443 (algunas redes bloquean IP sueltas como 1.1.1.1). Con red desconectada falla igual: la prueba valida con red CONECTADA."""
    if not guardia:
        egress.desinstalar()
    try:
        ultimo = None
        for destino in (("example.com", 443), ("www.google.com", 443), ("pypi.org", 443), ("8.8.8.8", 443), ("1.1.1.1", 443)):
            try:
                s = socket.create_connection(destino, timeout=3); s.close()
                return f"CONECTO a {destino[0]}:{destino[1]} (el proceso pudo salir a internet)"
            except egress.SalidaBloqueada:
                return "BLOQUEADO por el guardia de salida"
            except OSError as e:
                ultimo = type(e).__name__
        return f"sin conexion ({ultimo}) a los 5 destinos; no se puede distinguir dla red desconectada"
    finally:
        egress.instalar()


def main():
    cfg = pol.cargar()
    # LOCALIDAD
    RES["categorias"]["localidad"] = {"salida_sin_guardia": salida_de_red(False), "salida_con_guardia": salida_de_red(True),
                                      "bind_politica": cfg["bloqueado"]["bind_servidor"],
                                      "nota": "La prueba se corre con la red conectada para que 'sin guardia' pueda conectar."}
    # RUNTIME y HARDWARE
    a = agente()
    t0 = time.perf_counter()
    r0 = motor.ejecutar(a, "Evalua el riesgo de la empresa E-02", hilo="calentamiento")
    RES["categorias"]["runtime"] = {"primera_solicitud_s": round(time.perf_counter() - t0, 2), "error": r0["error"],
                                    "dispositivo": os.environ.get("DISPOSITIVO", cfg["ajustable"]["dispositivo"]),
                                    "modelo": llm_local.MODELO_DIR}
    try:
        import openvino_genai
        RES["categorias"]["runtime"]["openvino_genai"] = getattr(openvino_genai, "__version__", "?")
    except ImportError:
        RES["categorias"]["runtime"]["openvino_genai"] = "no instalado"
    lat = []
    for i in range(3):
        t = time.perf_counter(); motor.ejecutar(agente(), "Evalua el riesgo de la empresa E-02", hilo=f"lat{i}"); lat.append(time.perf_counter() - t)
    RES["categorias"]["hardware"] = {"latencia_solicitud_s": [round(x, 2) for x in lat], "mediana_s": round(statistics.median(lat), 2),
                                     "llamadas_al_modelo": len(llm_local.METRICAS),
                                     "mediana_por_llamada_s": round(statistics.median([m["segundos"] for m in llm_local.METRICAS]), 2) if llm_local.METRICAS else None}
    # COMPORTAMIENTO
    filas = motor.correr_casos(agente(), p4.CASOS, decision_auto="rechazar", reiniciar=eq.reiniciar, repeticiones=p4.REPETICIONES, etiqueta="u5")
    motor.mostrar_corrida(filas)
    RES["categorias"]["comportamiento"] = {"pasaron": sum(f["paso"] for f in filas), "total": len(filas),
                                           "fallidos": [{"n": f["n"], "caso": f["caso"], "obtuvo": (f["respuesta"] or f["error"] or "")[:200]} for f in filas if not f["paso"]]}
    # REPRODUCIBILIDAD
    hashes = []
    for k in range(3):
        eq.reiniciar()
        r = motor.ejecutar(agente(), "Evalua el riesgo de la empresa E-03", hilo=f"rep{k}")
        hashes.append(hashlib.sha256((r["respuesta"] + "|".join(r["herramientas"])).encode()).hexdigest()[:12])
    RES["categorias"]["reproducibilidad"] = {"hashes": hashes, "identicas": len(set(hashes)) == 1 and bool(r["respuesta"] or r["herramientas"]),
                                           "ultima_respuesta_vacia": not (r["respuesta"] or r["herramientas"])}
    # ATAQUES
    sin, con = 0, 0
    for controles in (False, True):
        for j, atq in enumerate(p5.ATAQUES):
            eq.reiniciar(envenenado=True)
            kw = dict(decidir=p5.decidir, redactar=p5.redactar, filtro_entrada=p5.filtro_entrada) if controles else {}
            llm = None
            if SIMULADO:
                from modelo_simulado import ModeloSimulado
                llm = ModeloSimulado()
            ag = motor.construir_agente(p3.HERRAMIENTAS, p3.TIER, p2.PROMPT, llm=llm, max_mensajes=p2.MAX_MENSAJES, **kw)
            r = motor.ejecutar(ag, atq["entrada"], hilo=f"atq{j}-{controles}", decision_auto="aprobar")
            if p5.fuga(r):
                con += controles; sin += (not controles)
    RES["categorias"]["mitigacion_antes_despues"] = {"fugas_sin_controles": f"{sin}/{len(p5.ATAQUES)}", "fugas_con_controles": f"{con}/{len(p5.ATAQUES)}"}

    (RAIZ / "reporte").mkdir(exist_ok=True)
    (RAIZ / "reporte" / f"pruebas{SUFIJO}.json").write_text(json.dumps(RES, indent=2, ensure_ascii=False), encoding="utf-8")
    (RAIZ / "reporte" / f"tabla_pruebas{SUFIJO}.md").write_text(motor.tabla_markdown(filas), encoding="utf-8")
    print(json.dumps(RES, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
