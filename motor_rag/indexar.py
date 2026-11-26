import time

import torch

from . import config
from .corpus import carregar_corpus, fragmentar
from .recuperacio import construir_index
from .recuperacio import _client


if __name__ == "__main__":
    t0 = time.perf_counter()
    fragments = fragmentar(carregar_corpus())
    t1 = time.perf_counter()
    construir_index(fragments)
    t2 = time.perf_counter()

    print(f"Fragments indexats: {len(fragments)}")
    nom = torch.cuda.get_device_name(0) if config.DISPOSITIU == "cuda" else config.DISPOSITIU
    print(f"Dispositiu: {config.DISPOSITIU} ({nom})")
    print(f"Temps de fragmentació: {t1 - t0:.1f} s")
    print(f"Temps d'indexació: {t2 - t1:.1f} s")
    print(f"Fragments desats a Chroma: {_client().get_collection(config.COLLECCIO).count()}")