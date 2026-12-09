"""Contrat de persistance (F05 / Omar) + implémentation en mémoire pour les tests."""
from __future__ import annotations

from typing import Optional, Protocol

from .schemas import ChatAnswer, HistoryTurn, SourceDetail
from .sources import passage_to_detail  # noqa: F401  (réutilisable par l'implémentation SQL)


class ConversationNotFoundError(Exception):
    """Conversation inexistante OU appartenant à un autre utilisateur (même erreur : pas de fuite d'information)."""


class ChatRepository(Protocol):
    """À implémenter par le back-end (SQLAlchemy + MySQL).

    Toutes les méthodes DOIVENT filtrer par `user_id` (isolation des historiques, cahier des charges 4.2)
    et lever ConversationNotFoundError sinon.
    """

    def get_history(self, user_id: int, conversation_id: int, limit: int) -> list[HistoryTurn]: ...

    def save_exchange(self, user_id: int, conversation_id: int, question: str, answer: ChatAnswer) -> int:
        """Enregistre la question, la réponse (est_refus inclus) et les lignes SOURCE_MESSAGE
        (voir sources.to_source_message_rows). Retourne l'id du message assistant. Une seule transaction."""
        ...

    def get_source_detail(self, user_id: int, message_id: int, passage_id: int) -> Optional[SourceDetail]:
        """Détail d'un passage, uniquement s'il est cité par un message d'une conversation de l'utilisateur."""
        ...
