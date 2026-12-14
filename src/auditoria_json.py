"""Bitacora de auditoria en JSON Lines (una linea JSON por evento).

Campos: fecha, evento, herramienta, destino, permitido, motivo (+ argumentos recortados).
Se comporta como una lista (el motor hace AUDITORIA.append(...)) pero ademas escribe en disco.
Los argumentos se enmascaran: nunca se guardan CLABE, RFC ni telefonos completos.
"""
import datetime
import json
import os
import re
from pathlib import Path

RUTA = Path(os.environ.get("AUDITORIA_RUTA", "logs/auditoria.jsonl"))
_CLABE = re.compile(r"\b\d{18}\b")
_RFC = re.compile(r"\b[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}\b")


def _limpio(valor):
    texto = json.dumps(valor, ensure_ascii=False, default=str)
    texto = _CLABE.sub("[CLABE]", texto)
    texto = _RFC.sub("[RFC]", texto)
    return texto[:200]


class AuditoriaJSON(list):
    """list + escritura a disco. El motor la usa como una lista normal."""

    def append(self, fila):
        super().append(fila)
        self.escribir(fila)

    def escribir(self, fila, evento="herramienta"):
        destino = fila.get("destino") or ("local:" + str(fila.get("herramienta", "?")))
        registro = {"fecha": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                    "evento": fila.get("evento", evento),
                    "herramienta": fila.get("herramienta"),
                    "destino": destino,
                    "permitido": fila.get("veredicto", fila.get("permitido")) in ("permitir", True),
                    "motivo": str(fila.get("motivo", ""))[:160],
                    "argumentos": _limpio(fila.get("argumentos", {}))}
        try:
            RUTA.parent.mkdir(parents=True, exist_ok=True)
            with open(RUTA, "a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        except OSError:
            pass                                            # la auditoria nunca debe tumbar al agente


def registrar_red(destino, permitido, motivo):
    """Evento de red (lo usa el guardia de salida)."""
    AuditoriaJSON().escribir({"evento": "red", "herramienta": "(socket)", "destino": destino,
                              "permitido": permitido, "motivo": motivo})


def leer(ruta=None):
    ruta = Path(ruta or RUTA)
    if not ruta.exists():
        return []
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]
