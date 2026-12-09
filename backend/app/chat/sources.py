"""F04 — Référencement des sources : extraction/validation des citations et enregistrement."""
from __future__ import annotations

import re

from .schemas import RetrievedPassage, SourceDetail, SourceRef

# Séparateurs acceptés : , ; ainsi que la virgule et le point-virgule arabes.
_CITATION_GROUP = re.compile(r"\[\s*(S\d+(?:\s*[,;،؛]\s*S\d+)*)\s*\]", re.IGNORECASE)
_ID = re.compile(r"S(\d+)", re.IGNORECASE)


def extract_cited_indices(text: str) -> list[int]:
    """Indices (1-based) cités dans le texte, dans l'ordre de première apparition, sans doublon."""
    seen: list[int] = []
    for group in _CITATION_GROUP.findall(text):
        for m in _ID.finditer(group):
            n = int(m.group(1))
            if n not in seen:
                seen.append(n)
    return seen


def resolve_citations(
    text: str, passages: list[RetrievedPassage], extrait_chars: int = 300
) -> tuple[str, list[SourceRef]]:
    """Vérifie que les sources citées font partie des passages récupérés (cahier des charges 4.3).

    - Les identifiants inconnus sont supprimés du texte (le LLM a cité autre chose que ce qu'on lui a fourni).
    - Les sources valides sont renumérotées [S1], [S2]... dans l'ordre de citation.
    Retourne (texte nettoyé, sources). Si `sources` est vide, la réponse n'est pas fondée.
    """
    valid = [n for n in extract_cited_indices(text) if 1 <= n <= len(passages)]
    remap = {old: new for new, old in enumerate(valid, start=1)}

    def _rewrite(match: re.Match[str]) -> str:
        olds = [int(m.group(1)) for m in _ID.finditer(match.group(1))]
        news: list[int] = []
        for o in olds:
            if o in remap and remap[o] not in news:
                news.append(remap[o])
        return "[" + ", ".join(f"S{n}" for n in sorted(news)) + "]" if news else ""

    cleaned = _CITATION_GROUP.sub(_rewrite, text)
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()

    sources: list[SourceRef] = []
    for old in valid:
        p = passages[old - 1]
        sources.append(
            SourceRef(
                label=f"S{remap[old]}",
                passage_id=p.passage_id,
                document_titre=p.document_titre,
                numero_article=p.numero_article,
                page=p.page,
                extrait=_excerpt(p.texte, extrait_chars),
                score_similarite=round(p.score, 4),
                rang=remap[old],
            )
        )
    return cleaned, sources


def _excerpt(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def to_source_message_rows(message_id: int, sources: list[SourceRef]) -> list[dict]:
    """Lignes prêtes pour la table SOURCE_MESSAGE (PK composée message_id + passage_id)."""
    return [
        {
            "message_id": message_id,
            "passage_id": s.passage_id,
            "score_similarite": s.score_similarite,
            "rang": s.rang,
        }
        for s in sources
    ]


def passage_to_detail(p: RetrievedPassage) -> SourceDetail:
    return SourceDetail(
        passage_id=p.passage_id,
        document_titre=p.document_titre,
        document_type=p.document_type,
        numero_article=p.numero_article,
        page=p.page,
        date_publication=p.date_publication,
        source=p.source,
        texte=p.texte,
    )
