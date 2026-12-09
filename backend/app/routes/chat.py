
import os
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AliasChoices, BaseModel, Field

from backend.app.auth import get_current_user
from backend.app.chat import (ChatAnswer, ChatService, ChatSettings, HistoryTurn, LLMUnavailableError,
                              OpenAICompatibleClient, RetrievedPassage, SourceDetail)
from backend.app.chat.repository import ConversationNotFoundError
from backend.app.chat.sources import to_source_message_rows
from backend.app.database import SessionLocal
from backend.app.models import Conversation, Message, Passage, SourceMessage, Utilisateur
from backend.app.schemas import MessageResponse, SourceResponse
from backend.rag.retrieval.retriever import SEUIL_PAR_DEFAUT, rechercher

router = APIRouter(prefix="/api/chat", tags=["Chat"])


# ---------- Recherche (F02) -> contrat Retriever d'Omar ----------

def _date_texte(d) -> Optional[str]:
    return d.isoformat()[:10] if d else None


class RechercheSemantique:
    def search(self, query: str, top_k: int) -> list[RetrievedPassage]:
        db = SessionLocal()  # appelé dans un thread (asyncio.to_thread) : session propre
        try:
            # seuil=0 : c'est ChatService qui applique min_similarity.
            resultats = rechercher(db, query, k=top_k, seuil=0)
            types = {p.id: p.document.type for p in db.query(Passage).filter(
                Passage.id.in_([r["passage_id"] for r in resultats]))}
        finally:
            db.close()
        return [
            RetrievedPassage(
                passage_id=r["passage_id"], document_id=r["document_id"], document_titre=r["document"],
                document_type=types.get(r["passage_id"]), numero_article=r["numero_article"], page=r["page"],
                texte=r["texte"], score=min(max(r["score"], 0.0), 1.0),
                date_publication=_date_texte(r["date"]), source=r["source"],
            )
            for r in resultats
        ]


# ---------- Persistance (F05) -> contrat ChatRepository d'Omar ----------

class DepotSQL:
    """Chaque méthode filtre par utilisateur (isolation des historiques)."""

    @staticmethod
    def _conversation(db, user_id: int, conversation_id: int) -> Conversation:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id,
                                             Conversation.utilisateur_id == user_id).first()
        if conv is None:
            raise ConversationNotFoundError(conversation_id)
        return conv

    def get_history(self, user_id: int, conversation_id: int, limit: int) -> list[HistoryTurn]:
        db = SessionLocal()
        try:
            conv = self._conversation(db, user_id, conversation_id)
            derniers = (db.query(Message).filter(Message.conversation_id == conv.id)
                        .order_by(Message.date_envoi.desc(), Message.id.desc()).limit(limit).all())
            return [HistoryTurn(auteur=m.auteur, contenu=m.contenu) for m in reversed(derniers)]
        finally:
            db.close()

    def save_exchange(self, user_id: int, conversation_id: int, question: str, answer: ChatAnswer) -> int:
        db = SessionLocal()
        try:
            conv = self._conversation(db, user_id, conversation_id)
            if conv.titre == "Nouvelle conversation" and not conv.messages:
                conv.titre = question[:80]  # titre lisible dans l'historique
            db.add(Message(conversation_id=conv.id, auteur="utilisateur", contenu=question))
            reponse = Message(conversation_id=conv.id, auteur="assistant", contenu=answer.contenu,
                              est_refus=answer.est_refus)
            db.add(reponse)
            db.flush()  # donne un id à la réponse
            for ligne in to_source_message_rows(reponse.id, answer.sources):
                db.add(SourceMessage(**ligne))
            conv.date_maj = datetime.utcnow()
            db.commit()  # une seule transaction : question + réponse + sources
            return reponse.id
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def get_source_detail(self, user_id: int, message_id: int, passage_id: int) -> Optional[SourceDetail]:
        db = SessionLocal()
        try:
            p = (db.query(Passage)
                 .join(SourceMessage, SourceMessage.passage_id == Passage.id)
                 .join(Message, Message.id == SourceMessage.message_id)
                 .join(Conversation, Conversation.id == Message.conversation_id)
                 .filter(Passage.id == passage_id, Message.id == message_id,
                         Conversation.utilisateur_id == user_id)
                 .first())
            if p is None:
                return None
            d = p.document
            return SourceDetail(passage_id=p.id, document_titre=d.titre, document_type=d.type,
                                numero_article=p.numero_article, page=p.page,
                                date_publication=_date_texte(d.date_publication), source=d.source, texte=p.texte)
        finally:
            db.close()


def get_chat_service() -> ChatService:
    """Dépendance FastAPI (remplaçable dans les tests par un faux LLM)."""
    reglages = ChatSettings(min_similarity=float(os.getenv("HAQQEK_MIN_SIMILARITY", SEUIL_PAR_DEFAUT)))
    return ChatService(retriever=RechercheSemantique(), llm=OpenAICompatibleClient(reglages),
                       repository=DepotSQL(), settings=reglages)


# ---------- Routes ----------

class ChatIn(BaseModel):
    conversation_id: int
    # « contenu » : envoyé par frontend/js/chat.js (Anas) ; « question » accepté aussi.
    contenu: str = Field(..., min_length=1, max_length=1000,
                         validation_alias=AliasChoices("contenu", "question"))


def _message_enregistre(message_id: int) -> MessageResponse:
    """La réponse telle qu'enregistrée, au format de GET /api/conversations/{id}/messages."""
    db = SessionLocal()
    try:
        m = db.get(Message, message_id)
        sources = sorted(m.sources, key=lambda s: s.rang or 0)
        return MessageResponse(
            id=m.id, auteur=m.auteur, contenu=m.contenu, est_refus=m.est_refus, date_envoi=m.date_envoi,
            sources=[SourceResponse(passage_id=s.passage_id, numero_article=s.passage.numero_article,
                                    texte=s.passage.texte, document_titre=s.passage.document.titre,
                                    score_similarite=s.score_similarite, rang=s.rang) for s in sources],
        )
    finally:
        db.close()


@router.post("", response_model=MessageResponse)
async def poser_question(req: ChatIn, user: Utilisateur = Depends(get_current_user),
                         service: ChatService = Depends(get_chat_service)):
    """Pose une question dans une conversation ; renvoie la réponse de l'assistant (avec ses sources)."""
    if not req.contenu.strip():
        raise HTTPException(422, "La question est vide.")
    try:
        message_id, _ = await service.ask(user.id, req.conversation_id, req.contenu)
    except ConversationNotFoundError:
        raise HTTPException(404, "Conversation introuvable.")
    except LLMUnavailableError:
        raise HTTPException(503, ChatService.llm_error_message(req.contenu))
    return _message_enregistre(message_id)


@router.get("/messages/{message_id}/sources/{passage_id}", response_model=SourceDetail)
async def detail_source(message_id: int, passage_id: int, user: Utilisateur = Depends(get_current_user),
                        service: ChatService = Depends(get_chat_service)):
    detail = await service.source_detail(user.id, message_id, passage_id)
    if detail is None:
        raise HTTPException(404, "Source introuvable.")
    return detail
