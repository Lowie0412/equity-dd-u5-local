"""Genera el SBOM (CycloneDX 1.5, JSON) de las dependencias instaladas listadas en requirements.txt
y de las dependencias transitivas presentes en el entorno. Incluye el modelo como componente de tipo machine-learning-model.
    python scripts/sbom.py        ->  SBOM.cdx.json
"""
import hashlib
import json
import re
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def nombres_requeridos():
    pend = [re.split(r"[=<>\[ ]", l.strip())[0].lower().replace("_", "-") for l in (RAIZ / "requirements.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")]
    vistos, resultado = set(), []
    while pend:
        n = pend.pop()
        if n in vistos:
            continue
        vistos.add(n)
        try:
            d = metadata.distribution(n)
        except metadata.PackageNotFoundError:
            continue
        resultado.append(d)
        for r in d.requires or []:
            if "extra ==" in r:
                continue
            pend.append(re.split(r"[=<>\[ ;(!~]", r.strip())[0].lower().replace("_", "-"))
    return sorted(resultado, key=lambda d: d.metadata["Name"].lower())


def main():
    comps = []
    for d in nombres_requeridos():
        nombre, version = d.metadata["Name"], d.version
        comps.append({"type": "library", "name": nombre, "version": version, "purl": f"pkg:pypi/{nombre.lower()}@{version}",
                      "licenses": [{"license": {"name": (d.metadata.get("License") or d.metadata.get("License-Expression") or "ver metadata")[:60]}}]})
    comps.append({"type": "machine-learning-model", "name": "Qwen2.5-1.5B-Instruct", "version": "INT4 OpenVINO IR",
                  "description": "Pesos NO incluidos en el repositorio; se descargan con scripts/descargar_modelo.py",
                  "externalReferences": [{"type": "website", "url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct"}],
                  "licenses": [{"license": {"name": "Apache-2.0 (verificar en la model card)"}}]})
    sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "equity-dd-u5-local", "version": "1.0.0"}},
            "components": comps}
    (RAIZ / "SBOM.cdx.json").write_text(json.dumps(sbom, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SBOM.cdx.json: {len(comps)} componentes")
    print("sha256 de requirements.txt:", hashlib.sha256((RAIZ / "requirements.txt").read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
