"""Prova d'integració dels models (paquet 4.2).

Recupera el context de dues preguntes de la bateria v1 (una amb resposta i una
de control), allibera la GPU i envia les preguntes a cada model disponible.

Ús:
    python -m motor_rag.prova_models                 # tots els models disponibles
    python -m motor_rag.prova_models qwen3:8b        # només els models indicats
    python -m motor_rag.prova_models gemini-3.7-flash # qualsevol model de Gemini
    python -m motor_rag.prova_models --llistar-gemini
"""

import gc
import json
import sys

from . import config
from .models import generar, preparar_model_local
from .prompt import es_abstencio, es_abstencio_literal

PREGUNTES = ["F1", "K1"]   # F1: factual amb resposta; K1: control sense resposta al corpus

MODELS = [
    ("ollama", "llama3.2:3b"),
    ("ollama", "phi4-mini"),
    ("ollama", "qwen3:8b"),
    ("ollama", "mistral:7b-instruct"),
    ("google", "gemini-3.8-flash"),
    ("groq", "llama-3.3-70b-versatile"),
    ("openrouter", "meta-llama/llama-3.3-70b-instruct"),
]


def llistar_gemini():
    from google import genai
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    for m in client.models.list():
        if "flash" in m.name and "generateContent" in (m.supported_actions or []):
            print(f"{m.name:45} {m.display_name}")


def contextos(codis):
    """Recupera el context de cada pregunta i allibera la GPU en acabar."""
    import torch
    from .recuperacio import carregar_index, construir_context, recuperar

    bateria = json.loads((config.ARREL / "evaluation" / "bateria" / "preguntes_v1.json").read_text(encoding="utf-8"))
    preguntes = {p["id"]: p["pregunta"] for p in bateria["preguntes"]}

    index = carregar_index()
    resultat = [(codi, preguntes[codi], construir_context(recuperar(index, preguntes[codi]))) for codi in codis]
    del index
    gc.collect()
    if torch.cuda.is_initialized():
        torch.cuda.empty_cache()   # la GPU queda lliure per als models d'Ollama
    return resultat


def models_disponibles(filtre):
    disponibles = []
    instal_lats = set()
    try:
        import ollama
        noms = {m.model for m in ollama.Client(host=config.OLLAMA_HOST).list().models}
        instal_lats = noms | {n.removesuffix(":latest") for n in noms}
    except Exception as e:
        print(f"Ollama no respon ({e}); s'ometen els models locals")
    # Permet provar qualsevol model de Gemini de la llista sense editar MODELS
    extra = [("google", f) for f in filtre if f.startswith("gemini-") and f not in dict(MODELS).values()]
    for proveidor, ident in MODELS + extra:
        if filtre and ident not in filtre:
            continue
        if proveidor == "ollama" and ident not in instal_lats:
            print(f"- {ident}: no instal·lat a Ollama (ollama pull {ident})")
        elif proveidor == "google" and not config.GEMINI_API_KEY:
            print(f"- {ident}: falta GEMINI_API_KEY al .env")
        elif proveidor == "groq" and not config.GROQ_API_KEY:
            print(f"- {ident}: falta GROQ_API_KEY al .env")
        elif proveidor == "openrouter" and not config.OPENROUTER_API_KEY:
            print(f"- {ident}: falta OPENROUTER_API_KEY al .env")
        else:
            disponibles.append((proveidor, ident))
    return disponibles


if __name__ == "__main__":
    if "--llistar-gemini" in sys.argv:
        llistar_gemini()
        sys.exit()

    # --pensament MINIMAL (o LOW, MEDIUM, HIGH): fixa el raonament intern de Gemini per a aquesta prova
    args = sys.argv[1:]
    if "--pensament" in args:
        i = args.index("--pensament")
        config.GEMINI_NIVELL_PENSAMENT = args[i + 1].upper()
        del args[i:i + 2]
        print(f"Raonament de Gemini: {config.GEMINI_NIVELL_PENSAMENT}")
    models = models_disponibles(args)
    preguntes = contextos(PREGUNTES)

    for proveidor, ident in models:
        print(f"\n=== {ident} ({proveidor})")
        if proveidor == "ollama":
            print(f"Càrrega del model: {preparar_model_local(ident):.1f} s")
        for codi, pregunta, context in preguntes:
            r = generar(proveidor, ident, pregunta, context)
            if r.error:
                print(f"[{codi}] ERROR {r.error}")
                continue
            avis = ""
            if proveidor == "ollama" and r.tokens_entrada and r.tokens_entrada + config.MAX_TOKENS > config.NUM_CTX:
                avis = "  AVÍS: el prompt pot no cabre a num_ctx"
            print(f"[{codi}] {r.temps_generacio_s:.1f} s · entrada {r.tokens_entrada} · sortida {r.tokens_sortida}"
                  f" · pensament {r.tokens_pensament} · {r.dispositiu}"
                  f"{f' · {r.memoria_mb:.0f} MB' if r.memoria_mb else ''} · versió {r.versio_model}"
                  f" · abstenció {es_abstencio(r.text)} (literal {es_abstencio_literal(r.text)}){avis}")
            print("    " + r.text[:400].replace("\n", "\n    "))
