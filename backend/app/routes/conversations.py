from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from backend.app.database import get_db
from backend.app.models import Conversation, Message, Utilisateur, SourceMessage, Passage
from backend.app.schemas import (
    ConversationCreate,
    ConversationRename,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    SourceResponse,
)
from backend.app.auth import get_current_user

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


# ──────────────────────────────────────────────
#  Helper: get a conversation ONLY if it belongs to the current user
# ──────────────────────────────────────────────

def _get_user_conversation(
    conv_id: int, user: Utilisateur, db: Session
) -> Conversation:
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conv_id,
            Conversation.utilisateur_id == user.id,  # ← ISOLATION
        )
        .first()
    )
    if not conv:
        raise HTTPException(404, "Conversation introuvable")
    return conv


# ──────────────────────────────────────────────
#  CRUD conversations
# ──────────────────────────────────────────────

@router.get("/", response_model=List[ConversationResponse])
def list_conversations(
    q: str | None = Query(None, description="Recherche dans les titres"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lister les conversations de l'utilisateur connecté (recherche par titre + pagination)."""
    requete = db.query(Conversation).filter(Conversation.utilisateur_id == current_user.id)
    if q:
        requete = requete.filter(Conversation.titre.ilike(f"%{q}%"))
    return requete.order_by(Conversation.date_maj.desc()).offset(skip).limit(limit).all()


@router.post("/", response_model=ConversationResponse, status_code=201)
def create_conversation(
    data: ConversationCreate,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Créer une nouvelle conversation."""
    conv = Conversation(utilisateur_id=current_user.id, titre=data.titre)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("/{conv_id}", response_model=ConversationResponse)
def get_conversation(
    conv_id: int,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulter une conversation."""
    return _get_user_conversation(conv_id, current_user, db)


@router.put("/{conv_id}", response_model=ConversationResponse)
def rename_conversation(
    conv_id: int,
    data: ConversationRename,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Renommer une conversation."""
    conv = _get_user_conversation(conv_id, current_user, db)
    conv.titre = data.titre
    db.commit()
    db.refresh(conv)
    return conv


@router.delete("/{conv_id}")
def delete_conversation(
    conv_id: int,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Supprimer une conversation et tous ses messages (cascade)."""
    conv = _get_user_conversation(conv_id, current_user, db)
    db.delete(conv)
    db.commit()
    return {"detail": "Conversation supprimée"}


# ──────────────────────────────────────────────
#  Messages inside a conversation
# ──────────────────────────────────────────────

@router.get("/{conv_id}/messages", response_model=List[MessageResponse])
def get_messages(
    conv_id: int,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Récupérer tous les messages d'une conversation (avec sources)."""
    conv = _get_user_conversation(conv_id, current_user, db)

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.date_envoi.asc())
        .all()
    )

    result = []
    for msg in messages:
        sources = []
        if msg.auteur == "assistant":
            for sm in msg.sources:
                passage = db.query(Passage).filter(Passage.id == sm.passage_id).first()
                if passage:
                    sources.append(
                        SourceResponse(
                            passage_id=passage.id,
                            numero_article=passage.numero_article,
                            texte=passage.texte,
                            document_titre=passage.document.titre if passage.document else None,
                            score_similarite=sm.score_similarite,
                            rang=sm.rang,
                        )
                    )
        result.append(
            MessageResponse(
                id=msg.id,
                auteur=msg.auteur,
                contenu=msg.contenu,
                est_refus=msg.est_refus,
                date_envoi=msg.date_envoi,
                sources=sources,
            )
        )
    return result


@router.post("/{conv_id}/messages", response_model=MessageResponse, status_code=201)
def send_message(
    conv_id: int,
    data: MessageCreate,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Enregistrer le message de l'utilisateur.
    
    NOTE: La réponse de l'assistant (via le pipeline RAG) sera ajoutée
    par l'endpoint /api/chat intégré par Anas. Cet endpoint ne sauvegarde
    que le message de l'utilisateur.
    """
    conv = _get_user_conversation(conv_id, current_user, db)

    message = Message(
        conversation_id=conv.id,
        auteur="utilisateur",
        contenu=data.contenu,
    )
    db.add(message)

    # Mettre à jour la date de dernière modification de la conversation
    from datetime import datetime
    conv.date_maj = datetime.utcnow()

    db.commit()
    db.refresh(message)

    return MessageResponse(
        id=message.id,
        auteur=message.auteur,
        contenu=message.contenu,
        est_refus=message.est_refus,
        date_envoi=message.date_envoi,
        sources=[],
    )
