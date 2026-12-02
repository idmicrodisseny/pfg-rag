"""Construeix l'índex vectorial del corpus.

Ús:
    python -m motor_rag.indexar                                   # corpus principal (corpus/raw)
    python -m motor_rag.indexar --carpeta corpus/usuari/la_meva_doc --colleccio corpus_la_meva_doc
"""

import argparse
import time

import torch

from . import config
from .corpus import carregar_carpeta, carregar_corpus, fragmentar
from .recuperacio import _client, construir_index


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--carpeta", help="Carpeta de documentació afegida (per defecte, el corpus principal).")
    parser.add_argument("--colleccio", default=config.COLLECCIO, help="Nom de la col·lecció de Chroma.")
    args = parser.parse_args()

    t0 = time.perf_counter()
    documents = carregar_carpeta(config.ARREL / args.carpeta) if args.carpeta else carregar_corpus()
    fragments = fragmentar(documents)
    t1 = time.perf_counter()
    construir_index(fragments, args.colleccio)
    t2 = time.perf_counter()

    print(f"Documents: {len(documents)}")
    print(f"Fragments indexats: {len(fragments)}")
    nom = torch.cuda.get_device_name(0) if config.DISPOSITIU == "cuda" else config.DISPOSITIU
    print(f"Dispositiu: {config.DISPOSITIU} ({nom})")
    print(f"Temps de fragmentació: {t1 - t0:.1f} s")
    print(f"Temps d'indexació: {t2 - t1:.1f} s")
    print(f"Temps total: {t2 - t0:.1f} s")
    print(f"Fragments desats a Chroma: {_client().get_collection(args.colleccio).count()}")
