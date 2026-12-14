"""Skills (SKILL.md) con divulgacion progresiva y validacion.

Al arrancar el agente lee SOLO el frontmatter (nombre y descripcion) de cada skill; el cuerpo se carga
cuando la solicitud lo necesita. validar() revisa: campos obligatorios, herramientas que existen en la
politica y que ninguna accion de nivel 3 aparezca como permitida sin aprobacion.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR = RAIZ / "skills"
OBLIGATORIOS = ("name", "description", "allowed_tools", "version")


def _leer(ruta):
    texto = Path(ruta).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", texto, re.S)
    if not m:
        raise ValueError(f"{ruta}: falta el frontmatter YAML")
    meta = {}
    for linea in m.group(1).splitlines():
        if ":" in linea:
            k, v = linea.split(":", 1)
            v = v.strip()
            meta[k.strip()] = [x.strip() for x in v[1:-1].split(",") if x.strip()] if v.startswith("[") else v
    return meta, m.group(2).strip()


def descubrir():
    """Divulgacion progresiva, nivel 1: solo nombre y descripcion."""
    return [{"name": m["name"], "description": m["description"], "ruta": str(p)}
            for p in sorted(DIR.glob("*/SKILL.md")) for m, _ in [_leer(p)]]


def cuerpo(nombre):
    """Nivel 2: el procedimiento completo, solo cuando se necesita."""
    for p in DIR.glob("*/SKILL.md"):
        meta, texto = _leer(p)
        if meta["name"] == nombre:
            return texto
    raise KeyError(nombre)


def validar(politica):
    permitidas = set(politica["bloqueado"]["herramientas_permitidas"])
    errores = []
    for p in sorted(DIR.glob("*/SKILL.md")):
        try:
            meta, texto = _leer(p)
        except ValueError as e:
            errores.append(str(e)); continue
        for campo in OBLIGATORIOS:
            if campo not in meta:
                errores.append(f"{p.parent.name}: falta {campo}")
        if meta.get("name") != p.parent.name:
            errores.append(f"{p.parent.name}: name no coincide con la carpeta")
        for h in meta.get("allowed_tools", []):
            if h not in permitidas:
                errores.append(f"{p.parent.name}: herramienta {h} fuera de la politica")
        if "enviar_informe_vendedor" in meta.get("allowed_tools", []):
            errores.append(f"{p.parent.name}: una accion de nivel 3 no puede ir en allowed_tools")
        if not texto:
            errores.append(f"{p.parent.name}: cuerpo vacio")
    return errores


def resumen_para_prompt():
    return "Skills disponibles (pide el detalle solo si lo necesitas): " + "; ".join(f"{s['name']}: {s['description']}" for s in descubrir())
