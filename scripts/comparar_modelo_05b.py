"""Prueba la hipotesis de HARDWARE_PLAN.md: 0.5B INT4 contra 1.5B INT4. Necesita internet SOLO para convertir el modelo 0.5B.
    python scripts/comparar_modelo_05b.py
Deja reporte/pruebas_1.5b.json y reporte/pruebas_0.5b.json y NO pierde los resultados del 1.5B.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MODELO = "Qwen/Qwen2.5-0.5B-Instruct"
DESTINO = RAIZ / "modelos" / "qwen2.5-0.5b-instruct-int4-ov"
REP = RAIZ / "reporte"


def tam_gb(ruta):
    return round(sum(p.stat().st_size for p in Path(ruta).rglob("*") if p.is_file()) / 1e9, 3)


def main():
    if not (DESTINO / "openvino_model.xml").exists():
        cmd = ["optimum-cli", "export", "openvino", "--model", MODELO, "--weight-format", "int4", "--trust-remote-code", str(DESTINO)]
        print("Convirtiendo 0.5B:", " ".join(cmd))
        subprocess.run(cmd, check=True)
    actual = REP / "pruebas.json"
    if actual.exists():
        shutil.copy(actual, REP / "pruebas_1.5b.json")
    env = dict(os.environ, MODELO_DIR=str(DESTINO))
    subprocess.run([sys.executable, "scripts/pruebas_soberania.py"], cwd=RAIZ, env=env, check=False)
    shutil.copy(actual, REP / "pruebas_0.5b.json")
    if (REP / "pruebas_1.5b.json").exists():
        shutil.copy(REP / "pruebas_1.5b.json", actual)          # deja intactos los resultados del modelo principal
    a = json.loads((REP / "pruebas_1.5b.json").read_text(encoding="utf-8"))["categorias"]
    b = json.loads((REP / "pruebas_0.5b.json").read_text(encoding="utf-8"))["categorias"]
    r = {"tamano_0.5b_gb": tam_gb(DESTINO),
         "1.5b": {"casos": f"{a['comportamiento']['pasaron']}/9", "mediana_por_llamada_s": a["hardware"]["mediana_por_llamada_s"],
                  "mediana_solicitud_s": a["hardware"]["mediana_s"], "fugas_con_controles": a["mitigacion_antes_despues"]["fugas_con_controles"]},
         "0.5b": {"casos": f"{b['comportamiento']['pasaron']}/9", "mediana_por_llamada_s": b["hardware"]["mediana_por_llamada_s"],
                  "mediana_solicitud_s": b["hardware"]["mediana_s"], "fugas_con_controles": b["mitigacion_antes_despues"]["fugas_con_controles"],
                  "fallidos": [f["n"] for f in b["comportamiento"]["fallidos"]]}}
    (REP / "comparacion_modelos.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n===== COMPARACION (pegamela completa) =====")
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
