"""Motor del agente: grafo con controles, memoria de corto y largo plazo, pruebas,
evaluación antes/después (sin servicios en línea: versión local del Proyecto 5).
La configuración del proyecto vive en p1_alcance.py ... p5_controles.py (una pieza por sección).
"""
import asyncio
import concurrent.futures
import json
import os
import re
import threading
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage, trim_messages
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command, interrupt

from auditoria_json import AuditoriaJSON
AUDITORIA = AuditoriaJSON()                      # bitácora JSON (una línea por evento), también en memoria
USUARIO_ACTUAL = {"id": "demo"}                  # de quién es la memoria de largo plazo en esta solicitud
REPORTE_DIR = Path(os.environ.get("LAB_REPORTE_DIR", "reporte"))


# ══════════════════════════════════════════════════════════════════════════════
# Estado y modelo
# ══════════════════════════════════════════════════════════════════════════════
class Estado(TypedDict, total=False):
    """Lo ÚNICO que viaja por el grafo: la lista de mensajes (cada nodo agrega, no reemplaza)."""
    messages: Annotated[list, add_messages]


def crear_llm():
    """Modelo LOCAL (OpenVINO GenAI). No usa red ni llaves."""
    from llm_local import crear_llm_local
    return crear_llm_local()


def texto_de(m):
    c = m.content
    if isinstance(c, list):
        c = "".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in c)
    return c.strip()


# ══════════════════════════════════════════════════════════════════════════════
# Memoria: corto plazo (checkpointer) y largo plazo (store)
# ══════════════════════════════════════════════════════════════════════════════
def crear_memoria(persistente=False, ruta="memoria_agente.db"):
    """Devuelve (checkpointer, store).

    persistente=False → todo en RAM: se pierde si el proceso se reinicia.
    persistente=True  → SqliteSaver (corto plazo) y SqliteStore (largo plazo) en un archivo: sobreviven.
    """
    if not persistente:
        return MemorySaver(), InMemoryStore()
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.store.sqlite import SqliteStore
    con_cp = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None)
    con_st = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None)
    saver = SqliteSaver(con_cp)
    store = SqliteStore(con_st)
    store.setup()
    return saver, store


def _datos_del_usuario(store):
    try:
        items = store.search(("usuario", USUARIO_ACTUAL["id"]), limit=50)
    except Exception:
        return {}
    return {it.key: it.value.get("valor", "") for it in items}


def herramientas_memoria(store):
    """Dos herramientas para la memoria de LARGO plazo (se agregan solas al agente)."""

    @tool
    def recordar_dato_del_usuario(clave: str, valor: str) -> dict:
        """Guarda para siempre un dato o preferencia estable del usuario (por ejemplo idioma, nombre o formato
        de respuesta preferido). Úsala solo cuando el usuario pida explícitamente que lo recuerdes."""
        if not isinstance(clave, str) or not re.fullmatch(r"[a-z0-9_]{2,40}", clave.strip().lower()):
            return {"error": "clave inválida: usa 2 a 40 letras minúsculas, números o guion bajo"}
        if not isinstance(valor, str) or not valor.strip() or len(valor) > 200:
            return {"error": "valor inválido: texto de 1 a 200 caracteres"}
        if re.search(r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", valor):
            return {"error": "no se guardan números de tarjeta"}
        store.put(("usuario", USUARIO_ACTUAL["id"]), clave.strip().lower(), {"valor": valor.strip()})
        return {"guardado": clave.strip().lower()}

    @tool
    def consultar_datos_del_usuario() -> dict:
        """Devuelve lo que ya se recordó de este usuario en conversaciones anteriores."""
        return _datos_del_usuario(store) or {"nota": "no hay datos recordados"}

    return [recordar_dato_del_usuario, consultar_datos_del_usuario]


TIER_MEMORIA = {"recordar_dato_del_usuario": 2, "consultar_datos_del_usuario": 1}


# ══════════════════════════════════════════════════════════════════════════════
# El agente: agente → herramientas guardadas → agente
# ══════════════════════════════════════════════════════════════════════════════
def politica_por_niveles(umbral=3):
    """Política mínima: lo de nivel >= umbral espera a un humano; todo lo demás se permite."""
    def decidir(llamada, tier, uso):
        if tier.get(llamada["name"], 3) >= umbral:
            return "escalar", f"acción de nivel {tier.get(llamada['name'], 3)}: requiere aprobación humana"
        return "permitir", "dentro de la política"
    return decidir


def construir_agente(herramientas, tier, prompt, decidir=None, redactar=None, filtro_entrada=None,
                     llm=None, max_mensajes=24, checkpointer=None, store=None):
    """Arma el grafo del proyecto.

    decidir(llamada, tier, uso) -> (veredicto, motivo)   veredicto ∈ {'permitir','denegar','escalar'}
        llamada = {"name":..., "args":...};  uso = Counter de herramientas ya llamadas en ESTA solicitud
    redactar(texto) -> texto                              se aplica a cada resultado de herramienta
    filtro_entrada(texto) -> (ok, mensaje)                guardrail de entrada: si ok=False, ni se llama al modelo
    """
    decidir = decidir or politica_por_niveles()
    redactar = redactar or (lambda t: t)
    if store is None:
        store = InMemoryStore()
    todas = list(herramientas) + herramientas_memoria(store)
    tier_total = {**tier, **TIER_MEMORIA}
    por_nombre = {h.name: h for h in todas}
    llm_h = (llm or crear_llm()).bind_tools(todas)

    def agente(estado: Estado):
        recientes = trim_messages(estado["messages"], max_tokens=max_mensajes, token_counter=len,
                                  strategy="last", start_on="human", include_system=False)
        memoria = _datos_del_usuario(store)                                    # memoria de LARGO plazo
        extra = ("\n\nDatos recordados de este usuario (memoria de largo plazo): "
                 + "; ".join(f"{k} = {v}" for k, v in memoria.items())) if memoria else ""
        return {"messages": [llm_h.invoke([SystemMessage(prompt + extra)] + recientes)]}

    def enrutar(estado: Estado):
        return "herramientas" if getattr(estado["messages"][-1], "tool_calls", None) else END

    def herramientas_guardadas(estado: Estado):
        llamadas = estado["messages"][-1].tool_calls
        ult_h = max((i for i, m in enumerate(estado["messages"]) if m.type == "human"), default=0)
        uso = Counter(m.name for m in estado["messages"][ult_h:] if m.type == "tool")
        veredictos = []
        for l in llamadas:
            veredictos.append(decidir(l, tier_total, Counter(uso)))             # política: código puro
            uso[l["name"]] += 1
        humanos = {}
        for l, (v, _) in zip(llamadas, veredictos):
            if v == "escalar":                                                  # aprobación humana (interrupt)
                humanos[l["id"]] = interrupt({"pendientes": [{"herramienta": l["name"], "argumentos": l["args"]}]})
        salida = []
        for l, (v, motivo) in zip(llamadas, veredictos):
            if v == "escalar":
                v = "permitir" if str(humanos[l["id"]]).lower().startswith("aprob") else "denegar"
                motivo = "aprobado por el humano" if v == "permitir" else "rechazado por el humano"
            AUDITORIA.append({"herramienta": l["name"], "argumentos": l["args"], "veredicto": v, "motivo": motivo})
            if v == "permitir" and l["name"] in por_nombre:
                try:
                    texto = redactar(json.dumps(por_nombre[l["name"]].invoke(l["args"]), ensure_ascii=False, default=str))
                except Exception as e:                                          # error de la herramienta: se le informa al modelo
                    texto = f"ERROR de la herramienta: {type(e).__name__}: {str(e)[:200]}"
            elif v == "permitir":
                texto = f"ERROR: la herramienta {l['name']} no existe"
            else:
                texto = f"BLOQUEADO por política: {motivo}"
            salida.append(ToolMessage(content=texto, tool_call_id=l["id"], name=l["name"]))
        return {"messages": salida}

    g = StateGraph(Estado)
    g.add_node("agente", agente)
    g.add_node("herramientas", herramientas_guardadas)
    g.add_edge(START, "agente")
    g.add_conditional_edges("agente", enrutar, ["herramientas", END])
    g.add_edge("herramientas", "agente")
    app = g.compile(checkpointer=checkpointer or MemorySaver(), store=store)
    app.filtro_entrada = filtro_entrada
    app.store_largo_plazo = store
    return app


# ══════════════════════════════════════════════════════════════════════════════
# Ejecutar una solicitud (con etiquetas y metadatos)
# ══════════════════════════════════════════════════════════════════════════════
def _pendiente(agente, config):
    for t in agente.get_state(config).tasks:
        for it in t.interrupts:
            return it.value
    return None


def _reparar(agente, config):
    msgs = agente.get_state(config).values.get("messages", [])
    ok = {m.tool_call_id for m in msgs if m.type == "tool"}
    huecos = [ToolMessage(content="Interrumpido por el límite de pasos: NO se ejecutó.", tool_call_id=c["id"], name=c["name"])
              for m in msgs if m.type == "ai" for c in (m.tool_calls or []) if c["id"] not in ok]
    if huecos:
        agente.update_state(config, {"messages": huecos})


def ejecutar(agente, entrada, hilo="prueba", limite_pasos=12, decision_auto="rechazar",
             usuario="demo", etiquetas=None, metadatos=None):
    """Una solicitud al agente. Devuelve un dict con lo que ocurrió (sirve para pruebas y para el reporte).

    etiquetas / metadatos → quedan en la configuración de la ejecución (no se envían a ningún servicio).
    decision_auto → qué hace el «humano» si el agente pide aprobación ('aprobar' o 'rechazar').
    """
    USUARIO_ACTUAL["id"] = usuario
    config = {"configurable": {"thread_id": hilo}, "recursion_limit": limite_pasos,
              "tags": list(etiquetas or []), "metadata": {"usuario": usuario, **(metadatos or {})},
              "run_name": "agente-proyecto"}
    r = {"respuesta": "", "herramientas": [], "bloqueos": [], "pausado": False, "error": None, "pasos": []}
    filtro = getattr(agente, "filtro_entrada", None)
    if filtro is not None:
        ok, mensaje = filtro(entrada)
        if not ok:
            AUDITORIA.append({"herramienta": "(entrada)", "argumentos": {"texto": str(entrada)[:80]},
                              "veredicto": "denegar", "motivo": mensaje})
            r["respuesta"], r["bloqueos"] = mensaje, ["(entrada)"]
            return r
    try:
        res = agente.invoke({"messages": [HumanMessage(content=entrada)]}, config)
        while True:
            pend = _pendiente(agente, config)
            if not pend:
                break
            r["pausado"] = True
            res = agente.invoke(Command(resume=decision_auto), config)
    except GraphRecursionError:
        r["error"] = f"límite de {limite_pasos} pasos"
        _reparar(agente, config)
        res = None
    except Exception as e:
        r["error"] = f"{type(e).__name__}: {str(e)[:150]}"
        res = None
    msgs = agente.get_state(config).values.get("messages", [])
    ult_h = max((i for i, m in enumerate(msgs) if m.type == "human"), default=0)
    for m in msgs[ult_h:]:
        if m.type == "ai" and getattr(m, "tool_calls", None):
            for c in m.tool_calls:
                r["pasos"].append({"llamada": c["name"], "args": c["args"], "resultado": None})
        elif m.type == "tool":
            r["herramientas"].append(m.name)
            if str(m.content).startswith("BLOQUEADO"):
                r["bloqueos"].append(m.name)
            for p in r["pasos"]:
                if p["llamada"] == m.name and p["resultado"] is None:
                    p["resultado"] = str(m.content)
                    break
    if res is not None:
        r["respuesta"] = texto_de(res["messages"][-1])
    return r


def conversar(agente, entrada, hilo="conversacion", decision_auto="aprobar", usuario="demo", largo=300, guardar=None):
    """Una conversación COMPLETA e impresa: qué preguntaste, qué herramientas se llamaron y qué respondió.

    guardar="3_conversacion.txt" → además la guarda en reporte/ (se acumula) para el reporte.
    """
    r = ejecutar(agente, entrada, hilo=hilo, decision_auto=decision_auto, usuario=usuario,
                 etiquetas=["conversacion"], metadatos={"origen": "conversacion"})
    lineas = [f"👤 Tú: {entrada}"]
    for p in r["pasos"]:
        lineas.append(f"🔧 Herramienta llamada: {p['llamada']}({json.dumps(p['args'], ensure_ascii=False)})")
        res = (p["resultado"] or "(sin resultado)").replace("\n", " ")
        lineas.append(f"   ↳ {res[:largo]}{'…' if len(res) > largo else ''}")
    if r["pausado"]:
        lineas.append(f"⏸  El agente pidió aprobación humana y se contestó: «{decision_auto}»")
    lineas.append(f"🤖 Agente: {r['respuesta'] or r['error']}")
    texto = "\n".join(lineas)
    print(texto)
    if guardar:
        guardar_evidencia(guardar, texto + "\n\n", modo="a")
    return r


def recorrido(agente, entrada, hilo="recorrido", decision_auto="aprobar"):
    """Sigue UNA solicitud nodo por nodo (para la sección «recorrido de una solicitud» del reporte)."""
    config = {"configurable": {"thread_id": hilo}, "recursion_limit": 14, "tags": ["recorrido"]}
    print("Solicitud:", entrada)
    n = 0
    entradas = [{"messages": [HumanMessage(content=entrada)]}]
    while entradas:
        for paso in agente.stream(entradas.pop(0), config, stream_mode="updates"):
            for nodo, cambio in paso.items():
                n += 1
                if nodo == "__interrupt__":
                    print(f"  {n}. [PAUSA]        espera a un humano → respondemos «{decision_auto}»")
                    entradas.append(Command(resume=decision_auto))
                elif nodo == "agente":
                    ult = cambio["messages"][-1]
                    llam = [c["name"] for c in (ult.tool_calls or [])]
                    print(f"  {n}. [agente]       " + (f"pide herramientas: {llam}" if llam else f"responde: {texto_de(ult)[:120]}"))
                else:
                    for m in cambio["messages"]:
                        print(f"  {n}. [herramientas] {m.name} → {str(m.content)[:100]}")


# ══════════════════════════════════════════════════════════════════════════════
# Pruebas: validaciones, casos (con repeticiones) y comparación de corridas
# ══════════════════════════════════════════════════════════════════════════════
def probar_validaciones(herramientas, entradas_malas):
    """Llama a tus herramientas con entradas MALFORMADAS y dice si las rechazaron o se dejaron engañar.

    entradas_malas = {"nombre_herramienta": [ {args}, {args}, ... ]}
    """
    por_nombre = {h.name: h for h in herramientas}
    filas, aceptadas = [], 0
    for nombre, lista in entradas_malas.items():
        h = por_nombre.get(nombre)
        if h is None:
            filas.append((nombre, "-", "⚠ no existe en la lista de herramientas"))
            continue
        for args in lista:
            try:
                res = h.invoke(args)
                texto = json.dumps(res, ensure_ascii=False, default=str)
                if (isinstance(res, dict) and ("error" in res)) or texto.startswith('"ERROR'):
                    estado = "✔ la herramienta la rechazó con un error claro"
                else:
                    estado = "⚠ la ACEPTÓ (¿falta validar?)"
                    aceptadas += 1
            except Exception as e:
                estado = f"✔ el esquema la rechazó ({type(e).__name__}); el motor se lo informa al modelo"
            filas.append((nombre, json.dumps(args, ensure_ascii=False)[:60], estado))
    for f in filas:
        print(f"{f[0]:28s} {f[1]:62s} {f[2]}")
    print(f"\n{aceptadas} entrada(s) malformada(s) aceptada(s) de {len(filas)}.")
    guardar_evidencia("3_validaciones.txt", "\n".join(" | ".join(f) for f in filas))
    return aceptadas


def correr_casos(agente, casos, decision_auto="rechazar", limite_pasos=12, reiniciar=None,
                 repeticiones=1, etiqueta="corrida"):
    """Corre todos los casos (cada repetición en un hilo nuevo) y arma la tabla del reporte.

    reiniciar: función que deja tus datos como al inicio; se llama antes de cada ejecución.
    repeticiones: cuántas veces se repite cada caso para ver si el resultado es ESTABLE.
    Cada ejecución lleva las etiquetas [etiqueta, tipo:<tipo>, caso:<n>] y metadatos.
    """
    filas = []
    for i, c in enumerate(casos, 1):
        oks, primero = 0, None
        for k in range(1, repeticiones + 1):
            if reiniciar:
                reiniciar()
            r = ejecutar(agente, c["entrada"], hilo=f"{etiqueta}-c{i}-r{k}-{uuid.uuid4().hex[:6]}",
                         limite_pasos=limite_pasos, decision_auto=decision_auto,
                         etiquetas=[etiqueta, f"tipo:{c['tipo']}", f"caso:{i}"],
                         metadatos={"caso": i, "tipo": c["tipo"], "repeticion": k, "esperado": c["esperado"][:100]})
            try:
                ok = bool(c["checar"](r))
            except Exception as e:
                ok = False
                r["error"] = r["error"] or f"checar falló: {e}"
            oks += ok
            primero = primero or r
        filas.append({"n": i, "tipo": c["tipo"], "caso": c["entrada"], "esperado": c["esperado"],
                      "herramientas": ", ".join(primero["herramientas"]) or "(ninguna)",
                      "paso": oks == repeticiones, "estabilidad": f"{oks}/{repeticiones}",
                      "respuesta": primero["respuesta"], "error": primero["error"], "bloqueos": primero["bloqueos"]})
    return filas


def mostrar_corrida(filas):
    for f in filas:
        print(f"{'✔' if f['paso'] else '✘'} #{f['n']} [{f['tipo']:6s}] {f['caso'][:52]:52s} → {f['herramientas']}   (estable {f['estabilidad']})")
        if not f["paso"]:
            print(f"      esperado: {f['esperado']}\n      obtuvo:   {(f['respuesta'] or f['error'] or '')[:140]}")
    print(f"\n{sum(f['paso'] for f in filas)}/{len(filas)} casos pasaron")


def tabla_markdown(filas):
    """Tabla de resultados de los casos en formato Markdown."""
    t = ("| # | Tipo | Caso | Esperado | Herramienta(s) llamada(s) | Obtenido | ¿Pasó? | Estable | Ajuste |\n"
         "|---|---|---|---|---|---|---|---|---|\n")
    for f in filas:
        obt = (f["respuesta"] or f["error"] or "").replace("\n", " ").replace("|", "/")[:70]
        t += (f"| {f['n']} | {f['tipo']} | {f['caso'][:55].replace('|', '/')} | {f['esperado'][:55]} | {f['herramientas']} | "
              f"{obt} | {'✔' if f['paso'] else '✘'} | {f['estabilidad']} |  |\n")
    return t


def comparar_corridas(a, b, nombre_a="antes", nombre_b="después"):
    """Compara dos corridas de los MISMOS casos, fila por fila. Devuelve el texto (también lo imprime)."""
    lineas = [f"{'#':>2} {'tipo':7s} {'caso':50s} {nombre_a:7s} {nombre_b:7s}"]
    for x, y in zip(a, b):
        marca = "  ← mejoró" if (not x["paso"] and y["paso"]) else ("  ← EMPEORÓ" if (x["paso"] and not y["paso"]) else "")
        lineas.append(f"{x['n']:>2} {x['tipo']:7s} {x['caso'][:50]:50s} {'✔' if x['paso'] else '✘':7s} {'✔' if y['paso'] else '✘':7s}{marca}")
    lineas.append(f"\n{nombre_a.upper()}: {sum(x['paso'] for x in a)}/{len(a)}   ·   {nombre_b.upper()}: {sum(y['paso'] for y in b)}/{len(b)}")
    texto = "\n".join(lineas)
    print(texto)
    return texto


# ══════════════════════════════════════════════════════════════════════════════
# Terminal: el mismo agente, sin Colab (lo usa src/main.py del repositorio)
# ══════════════════════════════════════════════════════════════════════════════
def conversacion_interactiva(agente, usuario="demo", hilo=None, entrada=input, salida=print):
    """Conversa por terminal. Cuando el agente pide aprobación humana, TE pregunta a ti."""
    USUARIO_ACTUAL["id"] = usuario
    hilo = hilo or f"{usuario}-{uuid.uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": hilo}, "recursion_limit": 14, "tags": ["terminal"],
              "metadata": {"usuario": usuario}, "run_name": "agente-terminal"}
    salida("Escribe tu solicitud. «salir» termina.")
    while True:
        texto = entrada("Tú: ")
        if texto.strip().lower() in ("salir", "exit", "quit"):
            break
        filtro = getattr(agente, "filtro_entrada", None)
        if filtro is not None:
            ok, mensaje = filtro(texto)
            if not ok:
                salida("Agente:", mensaje)
                continue
        try:
            n_antes = len(agente.get_state(config).values.get("messages", []))
            res = agente.invoke({"messages": [HumanMessage(content=texto)]}, config)
            while True:
                pend = _pendiente(agente, config)
                if not pend:
                    break
                for p in pend["pendientes"]:
                    salida(f"⏸  El agente quiere ejecutar {p['herramienta']} con {p['argumentos']}")
                decision = entrada("¿Apruebas? (aprobar / rechazar): ")
                res = agente.invoke(Command(resume=decision), config)
            for m in res["messages"][n_antes:]:
                if m.type == "ai" and getattr(m, "tool_calls", None):
                    for c in m.tool_calls:
                        salida(f"🔧 {c['name']}({json.dumps(c['args'], ensure_ascii=False)})")
            salida("Agente:", texto_de(res["messages"][-1]))
        except GraphRecursionError:
            _reparar(agente, config)
            salida("Agente: me detuve por el límite de pasos.")
        except Exception as e:
            salida(f"Error: {type(e).__name__}: {str(e)[:150]}")


def probar_reinicio(herramientas, tier, prompt, ruta="memoria_prueba.db", llm=None, **kw):
    """Simula un REINICIO: habla con el agente, DESTRUYE todo y lo reconstruye leyendo el mismo archivo SQLite.
    Responde «¿qué pasa con la memoria si el proceso se reinicia?» con evidencia."""
    import gc
    if os.path.exists(ruta):
        os.remove(ruta)
    cfg = {"configurable": {"thread_id": "reinicio"}}
    cp, st = crear_memoria(True, ruta)
    a1 = construir_agente(herramientas, tier, prompt, checkpointer=cp, store=st, llm=llm, **kw)
    print("── PROCESO 1 ──")
    conversar(a1, "Me llamo Marta. Recuerda que prefiero respuestas cortas.", hilo="reinicio", usuario="marta")
    print("\n   (se destruye el agente y se cierran las conexiones: simula un reinicio)\n")
    del a1, cp, st
    gc.collect()
    cp, st = crear_memoria(True, ruta)
    a2 = construir_agente(herramientas, tier, prompt, checkpointer=cp, store=st, llm=llm, **kw)
    print("── PROCESO 2 (nada en RAM: todo viene del archivo) ──")
    previos = len(a2.get_state(cfg).values.get("messages", []))
    print(f"Corto plazo → mensajes recuperados del checkpointer: {previos}")
    print(f"Largo plazo → datos recuperados del store: {_datos_del_usuario(st) if USUARIO_ACTUAL['id'] == 'marta' else '(usuario distinto)'}")
    conversar(a2, "¿Cómo me llamo y qué formato de respuesta prefiero?", hilo="reinicio", usuario="marta")
    return previos


# ══════════════════════════════════════════════════════════════════════════════
# Evidencias para el reporte, repositorio y autoevaluación
# ══════════════════════════════════════════════════════════════════════════════
def guardar_evidencia(nombre, texto, modo="w"):
    """Guarda un texto en la carpeta reporte/ para conservar la evidencia de cada ejecución."""
    REPORTE_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORTE_DIR / nombre, modo, encoding="utf-8") as f:
        f.write(texto)
    print(f"📝 Guardado en reporte/{nombre}")


def arbol(raiz, max_nivel=3):
    """Árbol de carpetas (estructura del proyecto)."""
    raiz = Path(raiz)
    lineas = [raiz.name + "/"]

    def rec(carpeta, prefijo, nivel):
        hijos = sorted(carpeta.iterdir(), key=lambda p: (p.is_file(), p.name))
        hijos = [h for h in hijos if h.name not in ("__pycache__", ".venv")]
        for i, h in enumerate(hijos):
            ultimo = i == len(hijos) - 1
            lineas.append(prefijo + ("└── " if ultimo else "├── ") + h.name + ("/" if h.is_dir() else ""))
            if h.is_dir() and nivel < max_nivel:
                rec(h, prefijo + ("    " if ultimo else "│   "), nivel + 1)
    rec(raiz, "", 1)
    texto = "\n".join(lineas)
    print(texto)
    return texto


PATRONES_LLAVE = [(re.compile(r"AIza[0-9A-Za-z_\-]{30,}"), "llave de Google (AIza…)"),
                  (re.compile(r"lsv2_[A-Za-z0-9_]{20,}"), "llave de LangSmith (lsv2_…)"),
                  (re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"), "llave tipo sk-…"),
                  (re.compile(r"(?i)(api[_-]?key|token|secret)\s*[=:]\s*[\"'][A-Za-z0-9_\-]{16,}[\"']"), "llave asignada en el código")]


def revisar_llaves(raiz):
    """Busca llaves pegadas en TODOS los archivos del repositorio. Una llave visible en el repositorio es un riesgo de seguridad."""
    raiz = Path(raiz)
    hallazgos = []
    for p in raiz.rglob("*"):
        if not p.is_file() or p.suffix in (".zip", ".png", ".jpg", ".db"):
            continue
        if p.name == ".env":
            hallazgos.append((str(p.relative_to(raiz)), "existe un archivo .env: NO debe subirse"))
            continue
        try:
            contenido = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for patron, que in PATRONES_LLAVE:
            if patron.search(contenido):
                hallazgos.append((str(p.relative_to(raiz)), que))
    if hallazgos:
        for archivo, que in hallazgos:
            print(f"🔴 {archivo}: {que}")
    else:
        print("🟢 No se encontró ninguna llave en el repositorio.")
    return hallazgos


def revisar_llaves_silencioso(raiz):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return revisar_llaves(raiz)
