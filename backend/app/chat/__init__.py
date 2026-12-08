"""F03 (Chatbot) et F04 (Référencement des sources) de Haqqek."""
from .config import ChatSettings
from .llm import LLMClient, LLMUnavailableError, OpenAICompatibleClient
from .retriever import Retriever
from .schemas import ChatAnswer, HistoryTurn, RetrievedPassage, SourceDetail, SourceRef
from .service import ChatService

__all__ = [
    "ChatService",
    "ChatSettings",
    "ChatAnswer",
    "HistoryTurn",
    "RetrievedPassage",
    "SourceRef",
    "SourceDetail",
    "Retriever",
    "LLMClient",
    "LLMUnavailableError",
    "OpenAICompatibleClient",
]
