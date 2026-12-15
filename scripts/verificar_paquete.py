"""Empaqueta el repo en un zip (sin modelos, .env, logs ni bases), calcula SHA-256, lo descomprime en una
carpeta LIMPIA y corre ahi las pruebas sin modelo. Es la prueba de que el paquete se instala y funciona.
    python scripts/verificar_paquete.py
Escribe reporte/paquete.json con el hash y el resultado.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EXCLUIR_DIRS = {".git", ".venv", "__pycache__", "modelos", "logs", "dist", ".pytest_cache"}
EXCLUIR_EXT = {".db", ".log", ".pyc", ".mp4"}
EXCLUIR_ARCHIVOS = {".env", "ajustes.local.json", "paquete.json"}  # paquete.json se escribe despues del zip: incluirlo cambiaria el hash
FECHA_FIJA = (2026, 12, 15, 0, 0, 0)  # fecha fija en el zip para que el hash sea reproducible


def incluir(p):
    rel = p.relative_to(RAIZ)
    return p.is_file() and not (set(rel.parts) & EXCLUIR_DIRS) and p.suffix not in EXCLUIR_EXT and p.name not in EXCLUIR_ARCHIVOS


def main():
    dist = RAIZ / "dist"
    dist.mkdir(exist_ok=True)
    destino = dist / "equity-dd-u5-local-1.0.0.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(RAIZ.rglob("*")):
            if incluir(p) and p != destino:
                info = zipfile.ZipInfo((Path("equity-dd-u5-local") / p.relative_to(RAIZ)).as_posix(), FECHA_FIJA)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, p.read_bytes())
    sha = hashlib.sha256(destino.read_bytes()).hexdigest()
    (dist / "SHA256SUMS.txt").write_text(f"{sha}  {destino.name}\n", encoding="utf-8")
    with tempfile.TemporaryDirectory() as limpia:
        with zipfile.ZipFile(destino) as z:
            z.extractall(limpia)
        carpeta = Path(limpia) / "equity-dd-u5-local"
        r = subprocess.run([sys.executable, "tests/verificar_local.py"], cwd=carpeta, capture_output=True, text=True)
        prohibidos = [str(p.relative_to(carpeta)) for p in carpeta.rglob("*") if p.name == ".env" or p.suffix in {".db", ".bin", ".safetensors"}]
    salida = {"paquete": destino.name, "sha256": sha, "pruebas_en_carpeta_limpia": "OK" if r.returncode == 0 else "FALLA",
              "archivos_prohibidos_en_el_zip": prohibidos}
    (RAIZ / "reporte").mkdir(exist_ok=True)
    (RAIZ / "reporte" / "paquete.json").write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-800:])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
