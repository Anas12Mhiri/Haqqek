"""Pipeline d'ingestion (F01 + F02, Ouissal) : importer, consulter, supprimer des documents juridiques.

Import d'un PDF : extraction des articles -> passages en base (« en_attente »)
-> vecteurs dans ChromaDB -> « termine » (ou « erreur »).
Les articles abrogés ne sont jamais conservés ni indexés.
"""
import logging
import os
import shutil
import uuid
from datetime import date, datetime, time

from fastapi import UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.models import Document, Passage, SourceMessage
from backend.rag.embeddings.embedding_model import embed_passages
from backend.rag.ingestion.pdf_extractor import extraire_passages
from backend.rag.ingestion.text_chunker import decouper
from backend.rag.vector_store import chroma_manager as vector_store

logger = logging.getLogger(__name__)

# backend/uploads (ce fichier est dans backend/rag/)
UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "..", "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)


class Introuvable(Exception):
    pass


class DocumentExistant(Exception):
    pass


class FichierInvalide(Exception):
    pass


class ExtractionEchouee(Exception):
    pass


# ---------- Indexation (F02) ----------

def indexer_passages(passages: list[Passage]) -> int:
    """Calcule les vecteurs des passages et les range dans ChromaDB. Renvoie le nombre de morceaux."""
    ids, textes, metas = [], [], []
    for p in passages:
        for i, morceau in enumerate(decouper(p.texte)):
            ids.append(f"{p.id}-{i}")
            textes.append(morceau)
            metas.append({"passage_id": p.id, "document_id": p.document_id,
                          "numero_article": p.numero_article or ""})
    if ids:
        vector_store.ajouter(ids, embed_passages(textes), metas, textes)
    return len(ids)


# ---------- Documents (F01) ----------

def nb_passages(db: Session, doc_id: int) -> int:
    return db.query(func.count(Passage.id)).filter(Passage.document_id == doc_id).scalar()


def importer_document(db: Session, fichier: UploadFile, titre: str, type: str,
                      numero: str | None, date_publication: date | None,
                      source: str | None) -> tuple[Document, int]:
    """Renvoie (document, nombre d'articles abrogés écartés)."""
    if not (fichier.filename or "").lower().endswith(".pdf"):
        raise FichierInvalide("Seuls les fichiers PDF sont acceptés.")

    existant = (
        db.query(Document)
        .filter(Document.titre == titre, Document.numero == numero)
        .first()
    )
    if existant and existant.statut_indexation == "erreur":
        # Import précédent raté : on le remplace au lieu de bloquer le réimport.
        supprimer_document(db, existant.id)
    elif existant:
        raise DocumentExistant(
            f"Ce document existe déjà (id {existant.id}). Supprime-le d'abord si tu veux le réimporter."
        )

    chemin = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}.pdf")
    with open(chemin, "wb") as f:
        shutil.copyfileobj(fichier.file, f)

    # date_publication est un DateTime dans models.py (Anas) : on stocke la date à minuit.
    doc = Document(titre=titre, type=type, numero=numero,
                   date_publication=datetime.combine(date_publication, time.min) if date_publication else None,
                   source=source, chemin_fichier=chemin, statut_indexation="en_attente")
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        extraits = extraire_passages(chemin)
        en_vigueur = [e for e in extraits if not e["abroge"]]  # les articles abrogés ne sont jamais conservés
        if not en_vigueur:
            raise ValueError("Aucun article détecté (PDF scanné ou format non reconnu).")
        passages = [
            Passage(document_id=doc.id, numero_article=e["numero_article"], page=e["page"], texte=e["texte"])
            for e in en_vigueur
        ]
        db.add_all(passages)
        db.commit()  # statut encore « en_attente » : passages en base, pas encore indexés
    except Exception as e:
        db.rollback()
        doc = db.get(Document, doc.id)
        doc.statut_indexation = "erreur"
        db.commit()
        raise ExtractionEchouee(str(e)) from e

    # F02 : indexation dans ChromaDB. En cas d'échec, les passages restent en base
    # et le document passe en « erreur » (relancer : python -m backend.rag.scripts.indexer_documents).
    try:
        indexer_passages(passages)
        doc.statut_indexation = "termine"
    except Exception:
        logger.exception("Indexation du document %s échouée", doc.id)
        doc.statut_indexation = "erreur"
    db.commit()

    return doc, len(extraits) - len(en_vigueur)


def lister_documents(db: Session) -> list[Document]:
    return db.query(Document).order_by(Document.id.desc()).all()


def consulter_document(db: Session, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc:
        raise Introuvable("Document introuvable.")
    return doc


def lister_passages(db: Session, doc_id: int, skip: int, limit: int) -> list[Passage]:
    consulter_document(db, doc_id)
    return (db.query(Passage).filter(Passage.document_id == doc_id)
              .order_by(Passage.id).offset(skip).limit(limit).all())


def supprimer_document(db: Session, doc_id: int) -> None:
    doc = consulter_document(db, doc_id)
    chemin = doc.chemin_fichier
    # Les sources du chat (SOURCE_MESSAGE) qui citent ses passages sont supprimées, comme le prévoit
    # le ondelete="CASCADE" de models.py (sinon SQLAlchemy tente de vider leur clé primaire et échoue).
    ids_passages = db.query(Passage.id).filter(Passage.document_id == doc_id)
    db.query(SourceMessage).filter(SourceMessage.passage_id.in_(ids_passages)).delete(synchronize_session=False)
    db.delete(doc)  # supprime aussi ses passages (cascade)
    db.commit()
    # F02 : retirer ses vecteurs. Après le commit : si ChromaDB échoue, il ne reste que des
    # vecteurs orphelins, que rechercher() ignore déjà.
    try:
        vector_store.supprimer_document(doc_id)
    except Exception:
        logger.exception("Suppression des vecteurs du document %s échouée", doc_id)
    if chemin and os.path.exists(chemin):
        os.remove(chemin)


def consulter_passage(db: Session, passage_id: int) -> Passage:
    p = db.get(Passage, passage_id)
    if not p:
        raise Introuvable("Passage introuvable.")
    return p
