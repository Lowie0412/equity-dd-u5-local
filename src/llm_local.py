"""Modelo de lenguaje LOCAL con OpenVINO GenAI (sin red, sin llaves).

Expone la misma interfaz minima que usa el motor: bind_tools(...) e invoke(mensajes) -> AIMessage.
El formato de herramientas es el nativo de Qwen2.5 (ChatML + <tool_call>{json}</tool_call>).
La carga del modelo es perezosa: importar este archivo no requiere openvino_genai.
"""
import json
import os
import re
import time
import uuid

from langchain_core.messages import AIMessage

MODELO_DIR = os.environ.get("MODELO_DIR", "modelos/qwen2.5-1.5b-instruct-int4-ov")
DISPOSITIVO = os.environ.get("DISPOSITIVO", "CPU")          # CPU o GPU (iGPU Intel UHD 730)
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "384"))
RE_LLAMADA = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
METRICAS = []                                               # latencia por llamada (evidencia de hardware)


def esquema_herramienta(h):
    """Descripcion JSON de una herramienta de LangChain para el prompt del modelo."""
    args = h.args_schema.model_json_schema().get("properties", {}) if h.args_schema is not None else {}
    return {"type": "function", "function": {"name": h.name, "description": (h.description or "").strip()[:300],
                                             "parameters": {"type": "object", "properties": args}}}


def a_chatml(system, mensajes, herramientas):
    """Convierte los mensajes de LangChain al texto ChatML que espera Qwen2.5."""
    if herramientas:
        system += ("\n\n# Tools\nPuedes llamar funciones. Firmas dentro de <tools></tools>:\n<tools>\n"
                   + "\n".join(json.dumps(esquema_herramienta(h), ensure_ascii=False) for h in herramientas)
                   + "\n</tools>\nPara llamar una funcion responde SOLO con:\n"
                   '<tool_call>\n{"name": <nombre>, "arguments": <objeto json>}\n</tool_call>')
    partes = [f"<|im_start|>system\n{system}<|im_end|>\n"]
    for m in mensajes:
        if m.type == "human":
            partes.append(f"<|im_start|>user\n{m.content}<|im_end|>\n")
        elif m.type == "ai":
            txt = m.content if isinstance(m.content, str) else str(m.content)
            for c in getattr(m, "tool_calls", None) or []:
                txt += f'\n<tool_call>\n{json.dumps({"name": c["name"], "arguments": c["args"]}, ensure_ascii=False)}\n</tool_call>'
            partes.append(f"<|im_start|>assistant\n{txt}<|im_end|>\n")
        elif m.type == "tool":
            partes.append(f"<|im_start|>user\n<tool_response>\n{m.content}\n</tool_response><|im_end|>\n")
    partes.append("<|im_start|>assistant\n")
    return "".join(partes)


def analizar_salida(texto):
    """Extrae (texto_visible, llamadas) de la salida cruda del modelo. Tolera JSON mal formado."""
    llamadas = []
    for crudo in RE_LLAMADA.findall(texto):
        try:
            d = json.loads(crudo)
            args = d.get("arguments", {})
            if isinstance(args, str):
                args = json.loads(args)
            llamadas.append({"name": str(d["name"]), "args": args if isinstance(args, dict) else {}, "id": f"c{uuid.uuid4().hex[:8]}"})
        except (ValueError, KeyError, TypeError):
            continue                                        # llamada ilegible: se ignora, no se ejecuta
    visible = RE_LLAMADA.sub("", texto).replace("<|im_end|>", "").strip()
    return visible, llamadas


class ModeloLocal:
    """LLM local. bind_tools devuelve una copia ligada a las herramientas (igual que LangChain)."""

    def __init__(self, ruta=None, dispositivo=None, herramientas=None, _pipe=None):
        self.ruta, self.dispositivo = ruta or MODELO_DIR, dispositivo or DISPOSITIVO
        self.herramientas = list(herramientas or [])
        self._pipe = _pipe

    def _pipeline(self):
        if self._pipe is None:
            import openvino_genai as ov_genai
            if not os.path.isdir(self.ruta):
                raise FileNotFoundError(f"No existe el modelo en {self.ruta}. Descargalo con: python scripts/descargar_modelo.py")
            self._pipe = ov_genai.LLMPipeline(self.ruta, self.dispositivo)
        return self._pipe

    def bind_tools(self, herramientas):
        return ModeloLocal(self.ruta, self.dispositivo, herramientas, self._pipeline_o_none())

    def _pipeline_o_none(self):
        return self._pipe

    def invoke(self, mensajes):
        system = mensajes[0].content if mensajes and mensajes[0].type == "system" else ""
        resto = [m for m in mensajes if m.type != "system"]
        prompt = a_chatml(system, resto, self.herramientas)
        pipe = self._pipeline()
        self._pipe = pipe
        t0 = time.perf_counter()
        # apply_chat_template=False: el prompt ya es ChatML; si no, GenAI lo envuelve otra vez en la plantilla del modelo
        salida = pipe.generate(prompt, max_new_tokens=MAX_TOKENS, do_sample=False, apply_chat_template=False)
        METRICAS.append({"segundos": round(time.perf_counter() - t0, 2), "dispositivo": self.dispositivo,
                         "caracteres_prompt": len(prompt)})
        visible, llamadas = analizar_salida(str(salida))
        return AIMessage(content=visible, tool_calls=llamadas)


def crear_llm_local():
    return ModeloLocal()
