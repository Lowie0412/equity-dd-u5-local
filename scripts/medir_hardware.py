"""Perfil de la maquina para HARDWARE_PLAN.md (CPU, nucleos, RAM, dispositivos OpenVINO). Sin red.
    python scripts/medir_hardware.py
"""
import ctypes
import json
import os
import platform
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ram_gb():
    if os.name == "nt":
        class MEM(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("carga", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("libre", ctypes.c_ulonglong),
                        ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
        m = MEM(); m.l = ctypes.sizeof(MEM); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.total / 2**30, 1), round(m.libre / 2**30, 1)
    return None, None


def main():
    total, libre = ram_gb()
    datos = {"sistema": platform.platform(), "procesador": platform.processor(), "nucleos_logicos": os.cpu_count(),
             "ram_total_gb": total, "ram_libre_gb": libre}
    try:
        import openvino as ov
        core = ov.Core()
        datos["openvino"] = ov.get_version() if hasattr(ov, "get_version") else getattr(ov, "__version__", "?")
        datos["dispositivos_openvino"] = {d: core.get_property(d, "FULL_DEVICE_NAME") for d in core.available_devices}
    except Exception as e:
        datos["dispositivos_openvino"] = f"no disponible: {type(e).__name__}"
    (RAIZ / "reporte").mkdir(exist_ok=True)
    (RAIZ / "reporte" / "hardware.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(datos, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
