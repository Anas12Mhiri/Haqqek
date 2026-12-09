"""Routes F01 (documents juridiques) et F02 (recherche sémantique) : Ouissal.
La logique est dans backend/rag/pipeline.py et backend/rag/retrieval/retriever.py.
"""
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.app.auth import require_admin
from backend.app.database import get_db
from backend.rag import pipeline
from backend.rag.retrieval.retriever import SEUIL_PAR_DEFAUT
from backend.rag.retrieval.retriever import rechercher as rechercher_passages

router = APIRouter(tags=["Documents"])


# ---------- Schémas ----------

# date_publication est un DateTime en base (models.py d'Anas) : on renvoie seulement la date.
DateSeule = Annotated[date | None, BeforeValidator(lambda v: v.date() if isinstance(v, datetime) else v)]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    titre: str
    type: str | None = None
    numero: str | None = None
    date_publication: DateSeule = None
    source: str | None = None
    statut_indexation: str  # en_attente | termine | erreur


class DocumentDetail(DocumentOut):
    nb_passages: int
    nb_abroges_ignores: int = 0


class PassageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_id: int
    numero_article: str | None = None
    page: int | None = None
    texte: str


class PassageDetail(PassageOut):
    """Pour l'écran « Détail d'une source » : le passage + les infos de son document."""
    document_titre: str
    document_date: DateSeule = None
    document_source: str | None = None


class RechercheIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    k: int = Field(5, ge=1, le=20)
    seuil: float = Field(SEUIL_PAR_DEFAUT, ge=0, le=1)


class ResultatOut(BaseModel):
    passage_id: int
    document_id: int
    document: str
    numero_article: str | None = None
    page: int | None = None
    date: DateSeule = None
    source: str | None = None
    texte: str
    score: float


class RechercheOut(BaseModel):
    question: str
    seuil: float
    nb_resultats: int
    resultats: list[ResultatOut]  # vide = rien de pertinent : le chatbot doit refuser


def _detail(db: Session, doc, nb_abroges: int = 0) -> DocumentDetail:
    return DocumentDetail(**DocumentOut.model_validate(doc).model_dump(),
                          nb_passages=pipeline.nb_passages(db, doc.id), nb_abroges_ignores=nb_abroges)


# ---------- Documents (F01) ----------

@router.post("/documents", response_model=DocumentDetail, status_code=201,
             dependencies=[Depends(require_admin)])
def importer_document(
    fichier: UploadFile = File(...),
    titre: str = Form(...),
    type: str = Form(...),
    numero: str | None = Form(None),
    date_publication: date | None = Form(None),
    source: str | None = Form(None),
    db: Session = Depends(get_db),
):
    try:
        doc, nb_abroges = pipeline.importer_document(db, fichier, titre, type, numero, date_publication, source)
    except pipeline.FichierInvalide as e:
        raise HTTPException(400, str(e))
    except pipeline.DocumentExistant as e:
        raise HTTPException(409, str(e))
    except pipeline.ExtractionEchouee as e:
        raise HTTPException(422, f"Échec de l'extraction : {e}")
    return _detail(db, doc, nb_abroges)


@router.get("/documents", response_model=list[DocumentOut])
def lister_documents(db: Session = Depends(get_db)):
    return pipeline.lister_documents(db)


@router.get("/documents/{doc_id}", response_model=DocumentDetail)
def consulter_document(doc_id: int, db: Session = Depends(get_db)):
    try:
        return _detail(db, pipeline.consulter_document(db, doc_id))
    except pipeline.Introuvable as e:
        raise HTTPException(404, str(e))


@router.get("/documents/{doc_id}/passages", response_model=list[PassageOut])
def passages_du_document(doc_id: int, skip: int = Query(0, ge=0),
                         limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    try:
        return pipeline.lister_passages(db, doc_id, skip, limit)
    except pipeline.Introuvable as e:
        raise HTTPException(404, str(e))


@router.delete("/documents/{doc_id}", status_code=204, dependencies=[Depends(require_admin)])
def supprimer_document(doc_id: int, db: Session = Depends(get_db)):
    try:
        pipeline.supprimer_document(db, doc_id)
    except pipeline.Introuvable as e:
        raise HTTPException(404, str(e))


@router.get("/passages/{passage_id}", response_model=PassageDetail, tags=["Passages"])
def detail_passage(passage_id: int, db: Session = Depends(get_db)):
    try:
        p = pipeline.consulter_passage(db, passage_id)
    except pipeline.Introuvable as e:
        raise HTTPException(404, str(e))
    d = p.document
    return PassageDetail(id=p.id, document_id=p.document_id, numero_article=p.numero_article, page=p.page,
                         texte=p.texte, document_titre=d.titre, document_date=d.date_publication,
                         document_source=d.source)


# ---------- Recherche sémantique (F02) ----------

@router.post("/search", response_model=RechercheOut, tags=["Recherche"])
def rechercher(req: RechercheIn, db: Session = Depends(get_db)):
    """Recherche sémantique seule (sans le chatbot) : sert à tester et à calibrer le seuil."""
    resultats = rechercher_passages(db, req.question, k=req.k, seuil=req.seuil)
    return {"question": req.question, "seuil": req.seuil,
            "nb_resultats": len(resultats), "resultats": resultats}
