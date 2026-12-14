"""Descarga y convierte el modelo a OpenVINO INT4 (UNA vez, con red). Despues el agente funciona sin red.

    python scripts/descargar_modelo.py

Equivale al comando:
    optimum-cli export openvino --model Qwen/Qwen2.5-1.5B-Instruct --weight-format int4 --trust-remote-code modelos/qwen2.5-1.5b-instruct-int4-ov

Muestra el tamano ANTES (pesos originales) y DESPUES (IR INT4) y los guarda en reporte/conversion.json.
Requiere: pip install -r requirements-conversion.txt
"""
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MODELO = "Qwen/Qwen2.5-1.5B-Instruct"
SALIDA = RAIZ / "modelos" / "qwen2.5-1.5b-instruct-int4-ov"


def tam_gb(ruta):
    return round(sum(p.stat().st_size for p in Path(ruta).rglob("*") if p.is_file()) / 1e9, 3)


def main():
    cmd = ["optimum-cli", "export", "openvino", "--model", MODELO, "--weight-format", "int4", "--trust-remote-code", str(SALIDA)]
    print("Ejecutando:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    from huggingface_hub import snapshot_download
    original = snapshot_download(MODELO, allow_patterns=["*.safetensors", "*.json"])     # ya en cache tras la conversion
    datos = {"modelo": MODELO, "precision": "INT4 (pesos, NNCF via optimum-intel)", "tamano_antes_gb": tam_gb(original),
             "tamano_despues_gb": tam_gb(SALIDA), "comando": " ".join(cmd)}
    (RAIZ / "reporte").mkdir(exist_ok=True)
    (RAIZ / "reporte" / "conversion.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(datos, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
