"""Configuration du chatbot (F03). Valeurs surchargeables par variables d'environnement."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class ChatSettings:
    # --- Anti-hallucination (cahier des charges 4.3) ---
    # default_factory signifie que la valeur par défaut sera calculée à l'instanciation .
    temperature: float = field(default_factory=lambda: _env_float("HAQQEK_LLM_TEMPERATURE", 0.1))
    # Seuil de similarité (0..1, plus haut = plus proche). À calibrer sur le jeu de test.
    min_similarity: float = field(default_factory=lambda: _env_float("HAQQEK_MIN_SIMILARITY", 0.35))
    top_k: int = field(default_factory=lambda: _env_int("HAQQEK_TOP_K", 5))
    #longeur max d'un passsage envoyé au llm en caractéres (pour éviter de dépasser le max_tokens du llm)
    max_passage_chars: int = 1500
    #Nombre d'anciens messages à conserver dans l'historique (pour éviter de dépasser le max_tokens du llm)
    max_history_turns: int = 6
    #longeur max d'une question envoyée au llm en caractéres 
    max_question_chars: int = 1000
    #longeur max d'une réponse générée par le llm en caractéres 
    max_tokens: int = 700

    # --- LLM (API compatible OpenAI : OpenAI, Groq, Mistral, Ollama, vLLM...) ---
    llm_base_url: str = field(default_factory=lambda: os.getenv("HAQQEK_LLM_BASE_URL", "https://api.openai.com/v1"))
    llm_api_key: str = field(default_factory=lambda: os.getenv("HAQQEK_LLM_API_KEY", ""))
    llm_model: str = field(default_factory=lambda: os.getenv("HAQQEK_LLM_MODEL", "gpt-4o-mini"))
    # Temps d'attente maximum pour la réponse du LLM (en secondes).
    llm_timeout_s: float = field(default_factory=lambda: _env_float("HAQQEK_LLM_TIMEOUT", 30.0))

