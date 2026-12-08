"""Schémas Pydantic partagés entre F02 (recherche), F03 (chat), F04 (sources) et l'API."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class RetrievedPassage(BaseModel):
    """Passage renvoyé par la recherche sémantique (F02)."""

    passage_id: int
    document_id: int
    document_titre: str
    document_type: Optional[str] = None
    numero_article: Optional[str] = None
    page: Optional[int] = None
    texte: str
    # Similarité normalisée dans [0, 1], plus haut = plus pertinent.
    score: float = Field(ge=0.0, le=1.0)
    date_publication: Optional[str] = None
    source: Optional[str] = None


class HistoryTurn(BaseModel):
    auteur: Literal["utilisateur", "assistant"]
    contenu: str


class SourceRef(BaseModel):
    """Source citée dans une réponse (affichée dans le chat, stockée via SOURCE_MESSAGE)."""

    label: str  # "S1", "S2"... tel qu'utilisé dans le texte de la réponse
    passage_id: int
    document_titre: str
    numero_article: Optional[str] = None
    page: Optional[int] = None
    extrait: str
    score_similarite: float
    rang: int  # 1 = première source citée


class SourceDetail(BaseModel):
    """Contenu de l'écran « Détail d'une source »."""

    passage_id: int
    document_titre: str
    document_type: Optional[str] = None
    numero_article: Optional[str] = None
    page: Optional[int] = None
    date_publication: Optional[str] = None
    source: Optional[str] = None
    texte: str


class ChatAnswer(BaseModel):
    contenu: str
    est_refus: bool = False
    motif_refus: Optional[Literal["hors_corpus", "sans_citation", "refus_modele"]] = None
    langue: Literal["fr", "ar"] = "fr"
    # Liste des sources citées dans la réponse snn liste vide 
    sources: list[SourceRef] = Field(default_factory=list) 
