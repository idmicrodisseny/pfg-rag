"""Connexió amb els models de llenguatge (paquet de treball 4.2).

Una sola funció, generar(), envia la mateixa pregunta i el mateix context a
qualsevol dels proveïdors amb els mateixos paràmetres, i retorna sempre un
ResultatGeneracio amb la resposta, el temps i els tokens. Els errors no
aturen l'execució: es retornen dins del resultat perquè quedin registrats.

Proveïdors:
  - ollama: models petits locals (llama3.2:3b, phi4-mini, qwen3:8b, mistral:7b-instruct)
  - google: Gemini Flash (Google AI Studio)
  - groq:   Llama 3.3 70B
  - openrouter: Llama 3.3 70B a través d'OpenRouter (si no es pot fer servir Groq)
"""

import time
from dataclasses import dataclass

from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from . import config
from .prompt import missatges


@dataclass
class ResultatGeneracio:
    text: str = ""
    temps_generacio_s: float | None = None
    tokens_entrada: int | None = None
    tokens_sortida: int | None = None
    tokens_pensament: int | None = None   # raonament intern facturat (models que en tenen)
    versio_model: str = ""                # digest d'Ollama o versió que retorna l'API
    memoria_mb: float | None = None       # memòria ocupada pel model (només locals, D9)
    dispositiu: str = ""
    error: str = ""


# ---------------------------------------------------------------------------
# Reintents davant de límits de peticions dels plans gratuïts
# ---------------------------------------------------------------------------

def _es_transitori(excepcio):
    """Errors que val la pena reintentar: límit de peticions (429) o servei saturat (5xx)."""
    codi = getattr(excepcio, "status_code", None) or getattr(excepcio, "code", None)
    # Una quota diària esgotada no es recupera esperant uns segons, i cada reintent
    # també compta com a petició: no es reintenta
    if codi == 429 and "PerDay" in str(excepcio):
        return False
    return codi in (429, 500, 502, 503, 504)


_reintentar = retry(
    retry=retry_if_exception(_es_transitori),
    wait=wait_exponential(multiplier=2, min=5, max=60),
    stop=stop_after_attempt(3),
    reraise=True,
)


# ---------------------------------------------------------------------------
# Ollama (models locals)
# ---------------------------------------------------------------------------

def _client_ollama():
    import ollama
    return ollama.Client(host=config.OLLAMA_HOST)


def preparar_model_local(identificador, num_ctx=config.NUM_CTX):
    """Carrega el model a memòria abans de mesurar, perquè el temps de càrrega
    no compti com a temps de generació. Retorna el temps de càrrega en segons."""
    client = _client_ollama()
    t0 = time.perf_counter()
    client.generate(model=identificador, prompt="", options={"num_ctx": num_ctx}, keep_alive="30m")
    return time.perf_counter() - t0


def alliberar_model_local(identificador):
    """Descarrega el model de la memòria, perquè no ocupi la GPU quan es passa al següent."""
    _client_ollama().generate(model=identificador, prompt="", keep_alive=0)


def _versio_ollama(client, identificador):
    for m in client.list().models:
        if m.model == identificador or m.model == f"{identificador}:latest":
            return m.digest[:12]
    return ""


def _memoria_ollama(client, identificador):
    """Memòria del model carregat i on s'executa (GPU, CPU o repartit)."""
    for m in client.ps().models:
        if m.model.split(":latest")[0] == identificador.split(":latest")[0]:
            mida, vram = m.size or 0, m.size_vram or 0
            if vram == 0:
                lloc = "CPU"
            elif vram >= mida:
                lloc = "GPU"
            else:
                lloc = f"GPU {100 * vram / mida:.0f}% + CPU"
            return mida / 2**20, lloc
    return None, ""


def _generar_ollama(identificador, sistema, usuari, temperatura, max_tokens, num_ctx, seed):
    client = _client_ollama()
    opcions = {"temperature": temperatura, "num_predict": max_tokens, "num_ctx": num_ctx, "seed": seed}
    # Sense raonament pas a pas (prompt v1): es desactiva als models que en tenen (qwen3)
    capacitats = client.show(identificador).capabilities or []
    extra = {"think": False} if "thinking" in capacitats else {}

    t0 = time.perf_counter()
    r = client.chat(
        model=identificador,
        messages=[{"role": "system", "content": sistema}, {"role": "user", "content": usuari}],
        options=opcions, keep_alive="30m", **extra,
    )
    temps = time.perf_counter() - t0

    memoria, lloc = _memoria_ollama(client, identificador)
    return ResultatGeneracio(
        text=r.message.content.strip(),
        temps_generacio_s=temps,
        tokens_entrada=r.prompt_eval_count,
        tokens_sortida=r.eval_count,
        versio_model=_versio_ollama(client, identificador),
        memoria_mb=memoria,
        dispositiu=lloc,
    )


# ---------------------------------------------------------------------------
# Google AI Studio (Gemini Flash)
# ---------------------------------------------------------------------------

@_reintentar
def _generar_google(identificador, sistema, usuari, temperatura, max_tokens, num_ctx, seed):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    t0 = time.perf_counter()
    r = client.models.generate_content(
        model=identificador,
        contents=usuari,
        config=types.GenerateContentConfig(
            system_instruction=sistema,
            temperature=temperatura,
            max_output_tokens=max_tokens,
            seed=seed,
            thinking_config=(types.ThinkingConfig(thinking_level=config.GEMINI_NIVELL_PENSAMENT)
                             if config.GEMINI_NIVELL_PENSAMENT else None),
        ),
    )
    temps = time.perf_counter() - t0

    us = r.usage_metadata
    return ResultatGeneracio(
        text=(r.text or "").strip(),
        temps_generacio_s=temps,
        tokens_entrada=us.prompt_token_count,
        tokens_sortida=us.candidates_token_count,
        tokens_pensament=us.thoughts_token_count,
        versio_model=r.model_version or "",
        dispositiu="API",
    )


# ---------------------------------------------------------------------------
# Groq (Llama 3.3 70B)
# ---------------------------------------------------------------------------

@_reintentar
def _generar_groq(identificador, sistema, usuari, temperatura, max_tokens, num_ctx, seed):
    from groq import Groq

    client = Groq(api_key=config.GROQ_API_KEY)
    t0 = time.perf_counter()
    r = client.chat.completions.create(
        model=identificador,
        messages=[{"role": "system", "content": sistema}, {"role": "user", "content": usuari}],
        temperature=temperatura,
        max_tokens=max_tokens,
        seed=seed,
    )
    temps = time.perf_counter() - t0

    return ResultatGeneracio(
        text=(r.choices[0].message.content or "").strip(),
        temps_generacio_s=temps,
        tokens_entrada=r.usage.prompt_tokens,
        tokens_sortida=r.usage.completion_tokens,
        versio_model=r.system_fingerprint or r.model,
        dispositiu="API",
    )


# ---------------------------------------------------------------------------
# OpenRouter (Llama 3.3 70B, alternativa a Groq)
# ---------------------------------------------------------------------------

@_reintentar
def _generar_openrouter(identificador, sistema, usuari, temperatura, max_tokens, num_ctx, seed):
    """OpenRouter encamina la petició a un dels proveïdors que serveixen el model.
    Si es fixa OPENROUTER_PROVEIDOR, sempre es fa servir el mateix (sense alternatives),
    perquè totes les execucions es facin en les mateixes condicions."""
    from openai import OpenAI

    client = OpenAI(api_key=config.OPENROUTER_API_KEY, base_url="https://openrouter.ai/api/v1", timeout=120)
    extra = {}
    if config.OPENROUTER_PROVEIDOR:
        extra["provider"] = {"order": [config.OPENROUTER_PROVEIDOR], "allow_fallbacks": False}
    t0 = time.perf_counter()
    r = client.chat.completions.create(
        model=identificador,
        messages=[{"role": "system", "content": sistema}, {"role": "user", "content": usuari}],
        temperature=temperatura, max_tokens=max_tokens, seed=seed, extra_body=extra or None,
    )
    temps = time.perf_counter() - t0

    proveidor = (r.model_extra or {}).get("provider", "")
    return ResultatGeneracio(
        text=(r.choices[0].message.content or "").strip(),
        temps_generacio_s=temps,
        tokens_entrada=r.usage.prompt_tokens if r.usage else None,
        tokens_sortida=r.usage.completion_tokens if r.usage else None,
        versio_model=f"{r.model} · {proveidor}" if proveidor else r.model,
        dispositiu="API",
    )


# ---------------------------------------------------------------------------
# Punt d'entrada comú
# ---------------------------------------------------------------------------

_PROVEIDORS = {"ollama": _generar_ollama, "google": _generar_google, "groq": _generar_groq,
               "openrouter": _generar_openrouter}


def generar(proveidor, identificador, pregunta, context, *,
            versio_prompt=config.VERSIO_PROMPT, temperatura=config.TEMPERATURA,
            max_tokens=config.MAX_TOKENS, num_ctx=config.NUM_CTX, seed=config.SEED):
    """Genera la resposta d'un model a una pregunta amb el context recuperat.

    num_ctx només s'aplica als models locals (D8): els models externs tenen
    finestres de context molt més grans i el context de k = 5 fragments hi cap sempre.
    """
    sistema, usuari = missatges(pregunta, context, versio_prompt)
    try:
        return _PROVEIDORS[proveidor](identificador, sistema, usuari,
                                      temperatura, max_tokens, num_ctx, seed)
    except Exception as e:  # es registra l'error i l'experiment continua
        return ResultatGeneracio(error=f"{type(e).__name__}: {e}")
