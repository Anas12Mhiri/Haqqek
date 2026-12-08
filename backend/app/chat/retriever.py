"""Contrat attendu de la recherche sémantique (F02, Anas)."""
from __future__ import annotations

from typing import Protocol

from .schemas import RetrievedPassage


class Retriever(Protocol):
    """À implémenter par F02 (ChromaDB + MySQL).

    Exigences :
    - retourne au plus `top_k` passages triés par score décroissant ;
    - `score` est une similarité dans [0, 1] (avec ChromaDB en cosinus : score = 1 - distance) ;
    - chaque passage porte le texte, l'article, le document et ses métadonnées.
    """

    def search(self, query: str, top_k: int) -> list[RetrievedPassage]: ...
