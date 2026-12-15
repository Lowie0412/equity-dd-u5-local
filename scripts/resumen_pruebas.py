"""Imprime el resumen medido de localidad, reproducibilidad y mitigacion (lee reporte/pruebas.json)."""
import json
from pathlib import Path

c = json.loads((Path(__file__).resolve().parent.parent / "reporte" / "pruebas.json").read_text(encoding="utf-8"))["categorias"]
print(json.dumps({k: c[k] for k in ("localidad", "reproducibilidad", "mitigacion_antes_despues")}, indent=2, ensure_ascii=False))
