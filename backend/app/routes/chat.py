from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.auth import get_current_user
from backend.app.chat import ChatService, OpenAICompatibleClient
from backend.app.chat.repository import ConversationNotFoundError
from backend.app.chat.retriever import SQLRAGRetriever
from backend.app.chat.service import LLMUnavailableError, RetrievalUnavailableError
from backend.app.chat.sql_repository import SQLChatRepository
from backend.app.database import get_db
from backend.app.models import Message, Utilisateur
from backend.app.schemas import ChatRequest, MessageResponse, SourceResponse

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("", response_model=MessageResponse, status_code=201)
async def chat(
    data: ChatRequest,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Répondre avec le corpus juridique et enregistrer l'échange et ses sources."""
    question = data.contenu.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Le message ne peut pas être vide")

    service = ChatService(
        retriever=SQLRAGRetriever(),
        llm=OpenAICompatibleClient(),
        repository=SQLChatRepository(),
    )
    try:
        assistant_message_id, answer = await service.ask(
            current_user.id, data.conversation_id, question
        )
    except ConversationNotFoundError:
        raise HTTPException(404, "Conversation introuvable")
    except LLMUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=ChatService.llm_error_message(data.contenu),
        ) from exc
    except RetrievalUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="Le service de recherche juridique est temporairement indisponible.",
        ) from exc

    assistant_message = db.query(Message).filter(Message.id == assistant_message_id).first()
    if assistant_message is None:
        raise HTTPException(500, "La réponse n'a pas pu être enregistrée")

    return MessageResponse(
        id=assistant_message.id,
        auteur=assistant_message.auteur,
        contenu=assistant_message.contenu,
        est_refus=assistant_message.est_refus,
        date_envoi=assistant_message.date_envoi,
        sources=[
            SourceResponse(
                passage_id=source.passage_id,
                numero_article=source.numero_article,
                texte=source.extrait,
                document_titre=source.document_titre,
                score_similarite=source.score_similarite,
                rang=source.rang,
            )
            for source in answer.sources
        ],
    )
