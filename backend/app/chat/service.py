"""F03 — Orchestration du chatbot : recherche -> seuil -> prompt contraint -> LLM -> vérification des citations."""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from .config import ChatSettings
from .llm import LLMClient, LLMUnavailableError
from .prompts import (
    DISCLAIMER,
    LLM_ERROR,
    NO_ANSWER_TOKEN,
    REFUSAL,
    build_messages,
    build_search_query,
    detect_language,
)
from .repository import ChatRepository
from .retriever import Retriever
from .schemas import ChatAnswer, HistoryTurn, SourceDetail
from .sources import resolve_citations

log = logging.getLogger("haqqek.chat")


class ChatService:
    def __init__(
        self,
        retriever: Retriever,
        llm: LLMClient,
        repository: Optional[ChatRepository] = None,
        settings: Optional[ChatSettings] = None,
    ) -> None:
        self.retriever = retriever
        self.llm = llm
        self.repo = repository
        self.s = settings or ChatSettings()

    # ------------------------------------------------------------------ pur (sans base de données)
    async def answer(self, question: str, history: Optional[list[HistoryTurn]] = None) -> ChatAnswer:
        """Génère une réponse fondée sur le corpus. Lève LLMUnavailableError si le LLM est KO."""
        history = history or []
        question = question.strip()
        if not question:
            raise ValueError("Question vide")
        question = question[: self.s.max_question_chars]
        lang = detect_language(question)

        # 1) Recherche sémantique (F02), puis seuil de similarité
        query = build_search_query(question, history)
        found = await asyncio.to_thread(self.retriever.search, query, self.s.top_k)
        passages = sorted(
            (p for p in found if p.score >= self.s.min_similarity), key=lambda p: p.score, reverse=True
        )[: self.s.top_k]
        if not passages:
            return self._refusal(lang, "hors_corpus")

        # 2) LLM avec prompt contraint et température basse
        messages = build_messages(question, passages, history, lang, self.s)
        raw = await self.llm.generate(messages, temperature=self.s.temperature, max_tokens=self.s.max_tokens)

        if raw.strip().strip(".").upper() == NO_ANSWER_TOKEN or NO_ANSWER_TOKEN in raw:
            return self._refusal(lang, "refus_modele")

        # 3) Citations obligatoires + vérification qu'elles appartiennent aux passages récupérés
        text, sources = resolve_citations(raw, passages)
        if not sources:
            log.warning("Réponse LLM sans citation valide, refus (question=%r)", question[:80])
            return self._refusal(lang, "sans_citation")

        return ChatAnswer(
            contenu=f"{text}\n\n{DISCLAIMER[lang]}",
            est_refus=False,
            langue=lang,
            sources=sources,
        )

    # ------------------------------------------------------------------ avec persistance (F05)
    async def ask(self, user_id: int, conversation_id: int, question: str) -> tuple[int, ChatAnswer]:
        """Charge l'historique de l'utilisateur, répond, enregistre message + sources. Retourne (message_id, réponse)."""
        repo = self._require_repo()
        history = await asyncio.to_thread(repo.get_history, user_id, conversation_id, self.s.max_history_turns)
        result = await self.answer(question, history)
        message_id = await asyncio.to_thread(repo.save_exchange, user_id, conversation_id, question.strip(), result)
        return message_id, result

    async def source_detail(self, user_id: int, message_id: int, passage_id: int) -> Optional[SourceDetail]:
        repo = self._require_repo()
        return await asyncio.to_thread(repo.get_source_detail, user_id, message_id, passage_id)

    # ------------------------------------------------------------------ utilitaires
    @staticmethod
    def llm_error_message(question: str) -> str:
        """Message clair pour l'API quand LLMUnavailableError est levée."""
        return LLM_ERROR[detect_language(question)]

    @staticmethod
    def _refusal(lang, motif) -> ChatAnswer:
        return ChatAnswer(
            contenu=f"{REFUSAL[lang]}\n\n{DISCLAIMER[lang]}",
            est_refus=True,
            motif_refus=motif,
            langue=lang,
            sources=[],
        )

    def _require_repo(self) -> ChatRepository:
        if self.repo is None:
            raise RuntimeError("ChatService a été créé sans ChatRepository")
        return self.repo


__all__ = ["ChatService", "LLMUnavailableError"]
