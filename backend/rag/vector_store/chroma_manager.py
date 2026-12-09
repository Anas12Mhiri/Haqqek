"""Stockage des vecteurs dans ChromaDB (F02).

Un élément ChromaDB = un morceau d'article.
id = "<passage_id>-<n° du morceau>", métadonnées : passage_id, document_id, numero_article.
"""
import os

import chromadb

# backend/chroma_data (ce fichier est dans backend/rag/vector_store/)
CHROMA_DIR = os.getenv(
    "CHROMA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "chroma_data")
)
COLLECTION = "passages"
# La recherche HNSW est approximative : avec ef_search=100 (défaut), elle ratait parfois le
# meilleur article (1 fois sur 8 pour une même question). 1000 candidats examinés = recherche
# quasi exhaustive pour notre corpus (quelques milliers de morceaux), sans coût mesurable.
EF_SEARCH = 1000

_collection = None


def get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        # embedding_function=None : c'est nous qui calculons les vecteurs (rag/embeddings/embedding_model.py).
        # cosine : distance = 1 - similarité, donc score = 1 - distance.
        col = client.get_or_create_collection(
            COLLECTION, embedding_function=None,
            configuration={"hnsw": {"space": "cosine", "ef_search": EF_SEARCH}},
        )
        # Collection créée avant ce réglage : on le met à jour (sans réindexer).
        if (col.configuration.get("hnsw") or {}).get("ef_search", 0) < EF_SEARCH:
            col.modify(configuration={"hnsw": {"ef_search": EF_SEARCH}})
        _collection = col
    return _collection


def ajouter(ids: list[str], vecteurs: list[list[float]], metadonnees: list[dict], textes: list[str]) -> None:
    get_collection().upsert(ids=ids, embeddings=vecteurs, metadatas=metadonnees, documents=textes)


def compter(document_id: int | None = None) -> int:
    col = get_collection()
    if document_id is None:
        return col.count()
    return len(col.get(where={"document_id": document_id}, include=[])["ids"])


def supprimer_document(document_id: int) -> None:
    """Retire de ChromaDB tous les morceaux d'un document."""
    get_collection().delete(where={"document_id": document_id})
