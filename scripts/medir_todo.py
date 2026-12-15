"""Corre TODAS las mediciones de U5 con un solo comando y guarda reporte/medicion_final.json.
    python scripts/medir_todo.py
Hace: perfil de hardware, pruebas de soberania con el modelo real (con memoria en uso y pico), puertos (netstat),
SBOM y paquete verificado en carpeta limpia. Con Wi-Fi ENCENDIDO (la prueba de localidad lo necesita).
"""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY = sys.executable


def memoria_proceso():
    """(en uso, pico) en GB del proceso actual. Solo Windows; en otros sistemas devuelve None."""
    try:
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        p = PMC(); p.cb = ctypes.sizeof(PMC)
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
        ctypes.windll.psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
        return round(p.WorkingSetSize / 2**30, 2), round(p.PeakWorkingSetSize / 2**30, 2)
    except Exception:
        return None, None


def correr(nombre, args):
    t0 = time.perf_counter()
    r = subprocess.run([PY] + args, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    print(f"[{'OK' if ok else 'FALLO'}] {nombre} ({time.perf_counter() - t0:.0f} s)")
    if not ok:
        print((r.stdout + r.stderr)[-800:])
    return {"ok": ok, "salida_final": (r.stdout.strip().splitlines() or [""])[-1][:200]}


def main():
    res = {}
    res["hardware"] = correr("medir_hardware", ["scripts/medir_hardware.py"])
    res["puertos"] = correr("puertos (netstat)", ["scripts/puertos.py"])
    res["sbom"] = correr("SBOM", ["scripts/sbom.py"])
    res["paquete"] = correr("paquete verificado en carpeta limpia", ["scripts/verificar_paquete.py"])
    # las pruebas con el modelo real corren en ESTE proceso para medir su memoria
    sys.path.insert(0, str(RAIZ / "scripts"))
    import pruebas_soberania
    print("[...] pruebas con el modelo real (unos 5 minutos)")
    pruebas_soberania.main()
    uso, pico = memoria_proceso()
    res["memoria_proceso_gb"] = {"en_uso_al_final": uso, "pico": pico}
    pj = RAIZ / "reporte" / "pruebas.json"
    if pj.exists():
        c = json.loads(pj.read_text(encoding="utf-8"))["categorias"]
        res["resumen"] = {"casos": f"{c['comportamiento']['pasaron']}/{c['comportamiento']['total']}",
                          "localidad": c["localidad"], "mediana_s": c["hardware"]["mediana_s"],
                          "fugas": c["mitigacion_antes_despues"]}
    (RAIZ / "reporte" / "medicion_final.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n===== RESUMEN (pegamelo completo) =====")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
