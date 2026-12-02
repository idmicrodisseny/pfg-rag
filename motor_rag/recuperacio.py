import chromadb
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

from . import config


def model_embeddings(dispositiu=config.DISPOSITIU):
    """Model e5 amb els prefixos que requereix (D5)."""
    return HuggingFaceEmbedding(
        model_name=config.MODEL_EMBEDDINGS,
        text_instruction=config.PREFIX_PASSATGE,
        query_instruction=config.PREFIX_CONSULTA,
        device=dispositiu,
        embed_batch_size=32,
    )


def _client():
    return chromadb.PersistentClient(path=str(config.DIR_INDEX))


def construir_index(fragments, nom_colleccio=config.COLLECCIO):
    """Calcula els embeddings dels fragments i els desa a Chroma, substituint l'índex anterior."""
    client = _client()
    try:
        client.delete_collection(nom_colleccio)
    except Exception:
        pass  # la col·lecció encara no existia
    colleccio = client.create_collection(nom_colleccio, metadata={"hnsw:space": "cosine"})
    store = ChromaVectorStore(chroma_collection=colleccio)
    context = StorageContext.from_defaults(vector_store=store)
    return VectorStoreIndex(fragments, storage_context=context,
                            embed_model=model_embeddings(), show_progress=True)


def carregar_index(nom_colleccio=config.COLLECCIO):
    """Obre l'índex ja construït sense recalcular res."""
    colleccio = _client().get_collection(nom_colleccio)
    store = ChromaVectorStore(chroma_collection=colleccio)
    return VectorStoreIndex.from_vector_store(
        store, embed_model=model_embeddings(config.DISPOSITIU_CONSULTA))

def recuperar(index, pregunta, k=config.K):
    """Retorna els k fragments més semblants a la pregunta, amb la seva puntuació."""
    return index.as_retriever(similarity_top_k=k).retrieve(pregunta)


def construir_context(resultats):
    """Fragments numerats amb el fitxer d'origen, en el format del prompt v1."""
    blocs = [
        f"[{i}] (source: {r.node.metadata['fitxer']})\n{r.node.get_content()}"
        for i, r in enumerate(resultats, start=1)
    ]
    return "\n\n".join(blocs)