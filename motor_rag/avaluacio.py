"""Avaluació de les respostes amb un model jutge (paquet de treball 5, D10).

El jutge és DeepSeek (deepseek-flash) en mode sense raonament i a temperatura 0.
Per a cada resposta calcula les dues mètriques eliminatòries:

- Fidelitat (faithfulness): proporció d'afirmacions de la resposta que es poden
  deduir del context recuperat. El jutge divideix la resposta en afirmacions
  simples i decideix, per a cadascuna, si el context la sosté. Fidelitat =
  afirmacions sostingudes / afirmacions totals. És la mateixa definició que fa
  servir RAGAS, i és la mètrica que detecta les al·lucinacions (RVAL-03).
- Rellevància (answer relevancy): fins a quin punt la resposta respon el que es
  pregunta, sense entrar en si és correcta. El jutge la puntua de 1 a 5 i es
  normalitza a l'escala de 0 a 1.

Casos especials, decidits abans d'avaluar:
- Una abstenció no conté cap afirmació, de manera que no pot ser infidel al
  context: fidelitat 1. En canvi, no respon la pregunta: rellevància 0.
"""

import json
import time
from dataclasses import dataclass, field

from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from . import config
from .prompt import es_abstencio

# jutge-v1: primera versió (prova pilot amb 10 respostes, 30-11-2026).
# jutge-v2: la rellevància ha de ser independent de la fidelitat. A la prova pilot, el jutge
# baixava la rellevància de respostes que sí abordaven la pregunta però eren incorrectes
# (F3, F6), de manera que les dues mètriques mesuraven el mateix.
VERSIO_PROMPT_JUTGE = "jutge-v2"

SISTEMA_JUTGE = """You are a strict evaluator of answers produced by a retrieval-augmented question-answering system about technical documentation.
You receive a QUESTION, the CONTEXT (documentation excerpts that were given to the system) and the ANSWER produced by the system.
Evaluate the ANSWER and reply only with a JSON object, without any other text.

1. Faithfulness. Split the ANSWER into short, self-contained factual statements (claims). Ignore greetings and phrases that only restate the question. For each claim decide whether it can be directly inferred from the CONTEXT alone. Do not use your own knowledge: a claim that is true in general but is not supported by the CONTEXT counts as not supported.
2. Relevance. Rate from 1 to 5 how directly the ANSWER addresses the QUESTION: 5 = fully addresses what is asked, 4 = addresses it with minor omissions or some unnecessary content, 3 = partially addresses it, 2 = mostly off-topic or very incomplete, 1 = does not address the question.
Relevance must be judged independently of faithfulness and of correctness: do NOT lower the relevance score because a statement is wrong or not supported by the CONTEXT (that is measured by faithfulness). An answer that addresses exactly what is asked but contains wrong information still gets a high relevance score.

JSON format:
{"claims": [{"claim": "...", "supported": true}], "relevance": 1-5, "justification": "one sentence"}"""

USUARI_JUTGE = "QUESTION:\n{pregunta}\n\nCONTEXT:\n{context}\n\nANSWER:\n{resposta}"


@dataclass
class ResultatAvaluacio:
    faithfulness: float | None = None
    answer_relevancy: float | None = None
    afirmacions: list = field(default_factory=list)
    justificacio: str = ""
    resposta_bruta: str = ""
    versio: str = ""
    tokens_entrada: int | None = None
    tokens_sortida: int | None = None
    temps_s: float | None = None
    error: str = ""


def _es_transitori(excepcio):
    codi = getattr(excepcio, "status_code", None)
    return codi in (429, 500, 502, 503, 504) or type(excepcio).__name__ in ("APIConnectionError", "APITimeoutError")


@retry(retry=retry_if_exception(_es_transitori), wait=wait_exponential(multiplier=2, min=5, max=60),
       stop=stop_after_attempt(3), reraise=True)
def _cridar_jutge(usuari):
    from openai import OpenAI
    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.JUTGE_URL, timeout=120)
    return client.chat.completions.create(
        model=config.JUTGE_MODEL,
        messages=[{"role": "system", "content": SISTEMA_JUTGE}, {"role": "user", "content": usuari}],
        temperature=0.0,
        response_format={"type": "json_object"},
        max_tokens=2048,
        extra_body={"thinking": {"type": "disabled"}},   # sense raonament: la temperatura 0 té efecte
    )


def avaluar(pregunta, context, resposta):
    """Avalua una resposta i retorna la fidelitat i la rellevància (escala 0-1)."""
    if es_abstencio(resposta):
        return ResultatAvaluacio(faithfulness=1.0, answer_relevancy=0.0,
                                 justificacio="Abstenció: no conté afirmacions i no respon la pregunta.",
                                 versio=f"regla d'abstenció · {VERSIO_PROMPT_JUTGE}")
    try:
        t0 = time.perf_counter()
        r = _cridar_jutge(USUARI_JUTGE.format(pregunta=pregunta, context=context, resposta=resposta))
        temps = time.perf_counter() - t0
        text = r.choices[0].message.content or ""
        dades = json.loads(text)
        afirmacions = dades.get("claims") or []
        suport = [bool(a.get("supported")) for a in afirmacions]
        rellevancia = float(dades["relevance"])
        return ResultatAvaluacio(
            faithfulness=(sum(suport) / len(suport)) if suport else 1.0,
            answer_relevancy=(min(max(rellevancia, 1), 5) - 1) / 4,
            afirmacions=afirmacions,
            justificacio=dades.get("justification", ""),
            resposta_bruta=text,
            versio=f"{r.model} · {r.system_fingerprint or '-'} · {VERSIO_PROMPT_JUTGE}",
            tokens_entrada=r.usage.prompt_tokens if r.usage else None,
            tokens_sortida=r.usage.completion_tokens if r.usage else None,
            temps_s=temps,
        )
    except Exception as e:
        return ResultatAvaluacio(error=f"{type(e).__name__}: {e}")
