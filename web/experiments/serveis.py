"""Frontera entre l'aplicació web i el motor RAG (RNF-08).

Aquest és l'únic mòdul de l'aplicació que importa el paquet motor_rag.
Les vistes i les ordres de gestió criden aquestes funcions i no accedeixen
mai directament a Chroma, a LlamaIndex ni als models de llenguatge.
"""

from collections import Counter
from datetime import datetime, timezone

from motor_rag import config


def parametres_corpus():
    """Paràmetres amb què s'ha construït l'índex (D5)."""
    return {
        "ruta": config.DIR_CORPUS.relative_to(config.ARREL).as_posix(),
        "colleccio_chroma": config.COLLECCIO,
        "model_embeddings": config.MODEL_EMBEDDINGS,
        "mida_fragment": config.MIDA_FRAGMENT,
        "solapament": config.SOLAPAMENT,
        "dispositiu": config.DISPOSITIU,
    }


def estat_index(nom_colleccio=None, mida_lot=5000):
    """Llegeix l'índex de Chroma sense calcular cap embedding.

    Retorna el nombre total de fragments, el nombre de fragments per fitxer
    i la data de l'última modificació de l'índex al disc.
    """
    import chromadb  # s'importa aquí perquè carregar l'aplicació web no depengui de Chroma

    client = chromadb.PersistentClient(path=str(config.DIR_INDEX))
    colleccio = client.get_collection(nom_colleccio or config.COLLECCIO)
    total = colleccio.count()

    per_fitxer = Counter()
    for inici in range(0, total, mida_lot):
        lot = colleccio.get(include=["metadatas"], limit=mida_lot, offset=inici)
        per_fitxer.update(m["fitxer"] for m in lot["metadatas"])

    fitxer_bd = config.DIR_INDEX / "chroma.sqlite3"
    data_index = datetime.fromtimestamp(fitxer_bd.stat().st_mtime, tz=timezone.utc)
    return total, per_fitxer, data_index


def ruta_document(ruta_relativa, ruta_corpus=None):
    """Ruta absoluta d'un fitxer del corpus a partir de la seva ruta relativa.

    ruta_corpus és la carpeta arrel del corpus relativa al repositori (camp Corpus.ruta);
    per defecte, la del corpus principal.
    """
    arrel = config.ARREL / ruta_corpus if ruta_corpus else config.DIR_CORPUS
    return arrel / ruta_relativa


# Carpeta on es desen els corpus afegits des de la interfície
DIR_CORPUS_USUARI = "corpus/usuari"


def carpeta_usuari(nom):
    return config.ARREL / DIR_CORPUS_USUARI / nom


def parametres_corpus_usuari(nom):
    """Paràmetres d'un corpus afegit: mateix model i fragmentació que el principal (D5)."""
    return {**parametres_corpus(), "ruta": DIR_CORPUS_USUARI, "colleccio_chroma": f"corpus_{nom}"}


# ---------------------------------------------------------------------------
# Execució d'experiments
# ---------------------------------------------------------------------------

def text_prompt(versio):
    """Text de la plantilla del prompt, tal com es desa a l'experiment."""
    from motor_rag.prompt import text_complet
    return text_complet(versio)


def obrir_index(nom_colleccio=None):
    """Obre l'índex per fer consultes (embeddings de la pregunta a la CPU)."""
    from motor_rag.recuperacio import carregar_index
    return carregar_index(nom_colleccio or config.COLLECCIO)


def recuperar(index, pregunta, k):
    """Recupera els k fragments d'una pregunta.

    Retorna el temps de recuperació, la llista de fragments com a tuples
    (fitxer, text, puntuacio) i el text de context que rebran els models.
    """
    import time
    from motor_rag.recuperacio import construir_context, recuperar as recuperar_motor

    t0 = time.perf_counter()
    resultats = recuperar_motor(index, pregunta, k)
    temps = time.perf_counter() - t0
    fragments = [(r.node.metadata["fitxer"], r.node.get_content(), r.score) for r in resultats]
    return temps, fragments, construir_context(resultats)


def tancar_index(index):
    """Allibera la memòria del model d'embeddings abans de la fase de generació."""
    import gc
    del index
    gc.collect()


def preparar_model(model_llm, num_ctx):
    """Carrega un model local a memòria; retorna el temps de càrrega (None si és extern)."""
    from motor_rag.models import preparar_model_local
    if model_llm.local:
        return preparar_model_local(model_llm.identificador, num_ctx)
    return None


def alliberar_model(model_llm):
    from motor_rag.models import alliberar_model_local
    if model_llm.local:
        alliberar_model_local(model_llm.identificador)


def generar(model_llm, pregunta, context, experiment):
    """Genera la resposta d'un model amb la configuració de l'experiment."""
    from motor_rag.models import generar as generar_motor
    return generar_motor(
        model_llm.proveidor, model_llm.identificador, pregunta, context,
        versio_prompt=experiment.versio_prompt, temperatura=experiment.temperatura,
        max_tokens=experiment.max_tokens, num_ctx=experiment.num_ctx,
    )


def es_abstencio(resposta):
    from motor_rag.prompt import es_abstencio as es_abstencio_motor
    return es_abstencio_motor(resposta)


def cost_estimat_eur(model_llm, resultat):
    """Cost estimat d'una execució en euros (D9), o None si falten hipòtesis.

    Models externs: tokens × tarifa pública per milió (els tokens de raonament es
    facturen com a sortida). Models locals: potència (GPU + CPU) × temps × preu del kWh.
    """
    from decimal import Decimal

    if resultat.error:
        return None
    if model_llm.local:
        if config.POTENCIA_INFERENCIA_W is None or config.PREU_KWH_EUR is None:
            return None
        kwh = config.POTENCIA_INFERENCIA_W * resultat.temps_generacio_s / 3600 / 1000
        return Decimal(str(round(kwh * config.PREU_KWH_EUR, 10)))
    if not (model_llm.preu_entrada_1M or model_llm.preu_sortida_1M) or config.TIPUS_CANVI_USD_EUR is None:
        return None
    sortida = (resultat.tokens_sortida or 0) + (resultat.tokens_pensament or 0)
    usd = ((resultat.tokens_entrada or 0) * model_llm.preu_entrada_1M
           + sortida * model_llm.preu_sortida_1M) / Decimal(1_000_000)
    return round(usd * Decimal(str(config.TIPUS_CANVI_USD_EUR)), 8)


def context_de(recuperacio):
    """Reconstrueix el context d'una recuperació a partir dels fragments desats,
    en el mateix format del prompt v1 que va rebre cada model."""
    blocs = [f"[{f.ordre}] (source: {f.document.ruta_relativa})\n{f.text}"
             for f in recuperacio.fragments.select_related("document").order_by("ordre")]
    return "\n\n".join(blocs)


def avaluar(pregunta, context, resposta):
    """Avalua una resposta amb el model jutge (fidelitat i rellevància)."""
    from motor_rag.avaluacio import avaluar as avaluar_motor
    return avaluar_motor(pregunta, context, resposta)


def model_jutge():
    return config.JUTGE_MODEL


def versio_prompt_jutge():
    from motor_rag.avaluacio import VERSIO_PROMPT_JUTGE
    return VERSIO_PROMPT_JUTGE
