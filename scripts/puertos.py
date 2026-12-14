"""Muestra los puertos en escucha (netstat) y dice si algo escucha en 0.0.0.0 (todas las interfaces).
    python scripts/puertos.py           (en Windows usa netstat -ano; en Linux/Mac, ss/netstat)
El agente NO abre ningun servidor: se espera 0 sockets en escucha atribuibles al proceso del agente.
Para mostrarlo en el video: dejar el agente corriendo en otra terminal y ejecutar este script.
"""
import json
import os
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def escuchando():
    cmd = ["netstat", "-ano"] if os.name == "nt" else ["ss", "-lntup"]
    texto = subprocess.run(cmd, capture_output=True, text=True).stdout
    filas = []
    for linea in texto.splitlines():
        if "LISTEN" in linea.upper() or "LISTENING" in linea.upper():
            m = re.search(r"(\[?[0-9a-fA-F:.*]+\]?):(\d+)\s", linea)
            if m:
                filas.append({"direccion": m.group(1), "puerto": int(m.group(2)), "linea": linea.strip()})
    return texto, filas


def main():
    texto, filas = escuchando()
    print(texto)
    abiertos = [f for f in filas if f["direccion"] in ("0.0.0.0", "[::]", "*", "::")]
    solo_local = [f for f in filas if f["direccion"] in ("127.0.0.1", "[::1]", "::1")]
    resumen = {"escuchando_total": len(filas), "en_0.0.0.0": len(abiertos), "solo_127.0.0.1": len(solo_local),
               "nota": "Esto es de TODA la maquina; para el agente compara con y sin el agente corriendo (el agente no abre puertos)."}
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    (RAIZ / "reporte").mkdir(exist_ok=True)
    (RAIZ / "reporte" / "puertos.json").write_text(json.dumps({**resumen, "filas": filas}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
