"""Embeddings multilingues (français + arabe) pour la recherche sémantique (F02)."""
from sentence_transformers import SentenceTransformer

MODEL_NAME = "intfloat/multilingual-e5-small"

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Charge le modèle une seule fois (le premier appel télécharge ~470 Mo)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed_passages(textes: list[str], batch_size: int = 16) -> list[list[float]]:
    # Le modèle e5 exige le préfixe « passage: » pour les textes à indexer.
    return get_model().encode(
        [f"passage: {t}" for t in textes],
        batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False,
    ).tolist()


def embed_question(question: str) -> list[float]:
    # ... et le préfixe « query: » pour les questions.
    return get_model().encode(
        f"query: {question}", normalize_embeddings=True, show_progress_bar=False
    ).tolist()