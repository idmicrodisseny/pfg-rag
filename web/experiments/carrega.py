"""Registre del corpus indexat en un projecte.

La fan servir l'ordre carregar_dades_inicials i la pantalla de projectes: un
projecte nou pot fer servir el corpus que ja hi ha indexat a Chroma, i aquí se'n
desa la configuració i la relació de documents (RD-02).
"""

import hashlib

from . import serveis
from .models import Corpus, Document


def hash_fitxer(ruta):
    """Resum SHA-256 del contingut d'un fitxer, per detectar si canvia."""
    resum = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            resum.update(bloc)
    return resum.hexdigest()


def registrar_corpus(projecte, temps_indexacio=None):
    """Crea o actualitza el corpus del projecte a partir de l'índex de Chroma.

    Retorna el corpus i el nombre de documents. Llança FileNotFoundError si un
    fitxer de l'índex ja no és al corpus original.
    """
    parametres = serveis.parametres_corpus()
    total, per_fitxer, data_index = serveis.estat_index()

    valors = {**parametres, "num_fragments": total, "data_indexacio": data_index}
    if temps_indexacio is not None:
        valors["temps_indexacio_s"] = temps_indexacio
    corpus, _ = Corpus.objects.update_or_create(
        projecte=projecte, nom=parametres["colleccio_chroma"], defaults=valors
    )

    for ruta_relativa, num_fragments in sorted(per_fitxer.items()):
        ruta = serveis.ruta_document(ruta_relativa)
        if not ruta.exists():
            raise FileNotFoundError(f"El fitxer {ruta_relativa} és a l'índex però no al corpus.")
        Document.objects.update_or_create(
            corpus=corpus, ruta_relativa=ruta_relativa,
            defaults={"font": ruta_relativa.split("/", 1)[0], "hash": hash_fitxer(ruta),
                      "num_fragments": num_fragments},
        )
    return corpus, len(per_fitxer)
