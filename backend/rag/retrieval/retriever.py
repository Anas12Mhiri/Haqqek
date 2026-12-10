"""F02 : recherche sémantique des passages (utilisée par /search et par le chatbot)."""
from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.models import Passage
from backend.rag.embeddings.embedding_model import embed_question
from backend.rag.vector_store import chroma_manager as vector_store

# Calibré avec rag/scripts/calibrer_seuil.py sur 5 textes (2 365 articles ; 14 questions dans / 7 hors
# corpus, 2026-12-10) : dans le corpus ≥ 0.847, hors corpus ≤ 0.844 (marge très faible). Les questions
# en arabe (≈ 0.80) sont refusées. À recalibrer après chaque import d'un nouveau texte.
SEUIL_PAR_DEFAUT = 0.846


def rechercher(db: Session, question: str, k: int = 5, seuil: float = SEUIL_PAR_DEFAUT) -> list[dict]:
    """Renvoie les k passages les plus proches de la question, du plus pertinent au moins pertinent.

    Liste vide = rien de pertinent (aucun score >= seuil) : le chatbot doit alors refuser de répondre.
    Clés : passage_id, document_id, document, numero_article, page, date, source, texte, score.
    """
    question = (question or "").strip()
    col = vector_store.get_collection()
    if not question or col.count() == 0:
        return []

    # On demande plus de morceaux que k : plusieurs morceaux peuvent venir du même article.
    r = col.query(query_embeddings=[embed_question(question)],
                  n_results=min(k * 3, col.count()), include=["metadatas", "distances"])

    meilleurs: dict[int, float] = {}  # passage_id -> meilleur score parmi ses morceaux
    for meta, distance in zip(r["metadatas"][0], r["distances"][0]):
        score = 1 - distance  # distance cosinus -> similarité
        pid = meta["passage_id"]
        if score >= seuil and score > meilleurs.get(pid, -1):
            meilleurs[pid] = score

    resultats = []
    for pid, score in sorted(meilleurs.items(), key=lambda x: x[1], reverse=True):
        p = db.get(Passage, pid)
        if p is None:  # vecteur orphelin (document supprimé) : on l'ignore
            continue
        d = p.document
        resultats.append({
            "passage_id": p.id,
            "document_id": d.id,
            "document": d.titre,
            "numero_article": p.numero_article,
            "page": p.page,
            "date": d.date_publication.date() if isinstance(d.date_publication, datetime) else d.date_publication,
            "source": d.source,
            "texte": p.texte,  # l'article entier, même si seul un morceau a été trouvé
            "score": round(score, 4),
        })
        if len(resultats) == k:
            break
    return resultats
