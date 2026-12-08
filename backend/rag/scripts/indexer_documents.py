"""Indexe dans ChromaDB les documents déjà en base mais pas encore indexés (statut ≠ « termine »).
Lancer depuis la racine du projet (Haqqek/) :  python -m backend.rag.scripts.indexer_documents
"""
from backend.app.database import SessionLocal
from backend.app.models import Document, Passage
from backend.rag.pipeline import indexer_passages
from backend.rag.vector_store import chroma_manager as vector_store

db = SessionLocal()
docs = db.query(Document).filter(Document.statut_indexation != "termine").all()
if not docs:
    print("Rien à indexer : tous les documents sont déjà indexés.")
for doc in docs:
    passages = db.query(Passage).filter(Passage.document_id == doc.id).all()
    if not passages:  # extraction ratée à l'import : rien à indexer, il faut réimporter le PDF
        print(f"Document {doc.id} ({doc.titre}) : aucun passage, ignoré (à réimporter)")
        continue
    try:
        nb = indexer_passages(passages)
        doc.statut_indexation = "termine"
        print(f"Document {doc.id} ({doc.titre}) : {len(passages)} passages -> {nb} morceaux indexés")
    except Exception as e:
        doc.statut_indexation = "erreur"
        print(f"Document {doc.id} ({doc.titre}) : ERREUR {e}")
    db.commit()
print(f"Total dans ChromaDB : {vector_store.compter()} morceaux")
db.close()
