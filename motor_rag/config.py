from pathlib import Path

# Rutes del projecte
ARREL = Path(__file__).resolve().parent.parent
DIR_CORPUS = ARREL / "corpus" / "raw"
DIR_INDEX = ARREL / "index" / "chroma"
COLLECCIO = "corpus_v1"

# Embeddings (D5)
MODEL_EMBEDDINGS = "intfloat/multilingual-e5-base"
PREFIX_PASSATGE = "passage: "
PREFIX_CONSULTA = "query: "
DISPOSITIU = "cuda"

# Fragmentació i recuperació (D5)
MIDA_FRAGMENT = 400
SOLAPAMENT = 50
K = 5