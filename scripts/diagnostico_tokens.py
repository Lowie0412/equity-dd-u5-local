"""Diagnostico a nivel de TOKENS de los casos que devuelven vacio (2, 3 y 8). Sin red.
    python scripts/diagnostico_tokens.py
Prueba variantes (decodificacion, supresion del fin de texto, una sola herramienta) y guarda reporte/diagnostico_tokens.txt.
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import egress                                                  # noqa: E402
egress.instalar()
import openvino_genai as ov                                    # noqa: E402
import llm_local, p2_diseno as p2, p3_herramientas as p3        # noqa: E402
from langchain_core.messages import HumanMessage               # noqa: E402

pipe = ov.LLMPipeline(llm_local.MODELO_DIR, llm_local.DISPOSITIVO)
tok = pipe.get_tokenizer()
sal = [f"eos_token_id del tokenizador: {tok.get_eos_token_id()}"]
CASOS = [("Un comprador ofrece 250000 USD por E-03, cuanto son en pesos con la tabla local?", "valor_en_mxn"),
         ("Busca en las guias como interpretar la concentracion de clientes", "buscar_guia_local"),
         ("Convierte 5000 XYZ a pesos", "valor_en_mxn"),
         ("Evalua el riesgo de la empresa E-03", "banderas_riesgo")]


def correr(etq, prompt, **cfg):
    try:
        ids = tok.encode([prompt], add_special_tokens=False).input_ids
        c = ov.GenerationConfig()
        c.max_new_tokens = 80
        for k, v in cfg.items():
            setattr(c, k, v)
        r = pipe.generate(ids, c)
        t = [int(x) for x in r.tokens[0]]
        sal.append(f"  [{etq}] n={len(t)} ids={t[:12]} texto_con_especiales={tok.decode(t, skip_special_tokens=False)[:200]!r}")
    except Exception as e:                                     # el diagnostico no debe romperse por una variante
        sal.append(f"  [{etq}] ERROR {type(e).__name__}: {str(e)[:150]}")


for entrada, herr in CASOS:
    sal.append(f"\nENTRADA: {entrada}")
    todas = [h for h in p3.HERRAMIENTAS]
    una = [h for h in p3.HERRAMIENTAS if h.name == herr]
    p_todas = llm_local.a_chatml(p2.PROMPT, [HumanMessage(entrada)], todas)
    p_una = llm_local.a_chatml(p2.PROMPT, [HumanMessage(entrada)], una)
    correr("A greedy 8 herramientas", p_todas, do_sample=False)
    correr("B greedy min_new_tokens=12", p_todas, do_sample=False, min_new_tokens=12)
    correr("C muestreo T=0.3", p_todas, do_sample=True, temperature=0.3, top_p=0.9, rng_seed=7)
    correr("D greedy solo su herramienta", p_una, do_sample=False)
(RAIZ / "reporte").mkdir(exist_ok=True)
(RAIZ / "reporte" / "diagnostico_tokens.txt").write_text("\n".join(sal), encoding="utf-8")
print("\n".join(sal))
