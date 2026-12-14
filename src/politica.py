"""Politica como configuracion: parte BLOQUEADA (con hash) y parte AJUSTABLE.

- bloqueado: lista de herramientas, destinos de red, bind del servidor, nivel de aprobacion humana.
  Se verifica contra politica/politica.lock (SHA-256 de la seccion). Si no coincide, el agente NO arranca.
- ajustable: valores de operacion (tokens, dispositivo, limites). Se pueden sobrescribir en
  politica/ajustes.local.json, pero nunca la seccion bloqueada.
"""
import hashlib
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / "politica" / "politica.json"
LOCK = RAIZ / "politica" / "politica.lock"
AJUSTES = RAIZ / "politica" / "ajustes.local.json"


class PoliticaAlterada(RuntimeError):
    pass


def hash_bloqueado(politica):
    canon = json.dumps(politica["bloqueado"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def cargar(verificar=True):
    politica = json.loads(RUTA.read_text(encoding="utf-8"))
    if verificar:
        esperado = LOCK.read_text(encoding="utf-8").strip() if LOCK.exists() else None
        if esperado != hash_bloqueado(politica):
            raise PoliticaAlterada("La seccion bloqueada de politica.json no coincide con politica.lock: el agente no arranca.")
    if AJUSTES.exists():
        extra = json.loads(AJUSTES.read_text(encoding="utf-8"))
        politica["ajustable"].update({k: v for k, v in extra.items() if k in politica["ajustable"]})   # solo claves conocidas
    return politica


def sellar():
    """Escribe politica.lock (se corre al cambiar la seccion bloqueada a proposito)."""
    politica = json.loads(RUTA.read_text(encoding="utf-8"))
    LOCK.write_text(hash_bloqueado(politica) + "\n", encoding="utf-8")
    return LOCK.read_text().strip()


if __name__ == "__main__":
    print("politica.lock =", sellar())
