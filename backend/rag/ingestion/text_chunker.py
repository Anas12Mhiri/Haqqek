"""Découpe des articles trop longs pour le modèle d'embeddings (limite de 512 tokens).

Les morceaux ne vont que dans ChromaDB : en base, l'article reste entier,
et chaque morceau garde le passage_id (donc le numero_article) de son article.
"""
import re

MAX_CARACTERES = 1500  # environ 370 tokens (≈ 4 caractères par token), marge sous 512

# Fin de phrase ou de proposition : on coupe de préférence après ". ", "; " ou ": "
_COUPURE_RE = re.compile(r"(?<=[.;:])\s+")


def decouper(texte: str, max_car: int = MAX_CARACTERES) -> list[str]:
    if len(texte) <= max_car:
        return [texte]

    morceaux, courant = [], ""
    for phrase in _COUPURE_RE.split(texte):
        # Phrase seule trop longue : on la coupe sur les espaces.
        while len(phrase) > max_car:
            coupe = phrase.rfind(" ", 0, max_car)
            coupe = coupe if coupe > 0 else max_car
            if courant:
                morceaux.append(courant)
                courant = ""
            morceaux.append(phrase[:coupe].strip())
            phrase = phrase[coupe:].strip()
        if courant and len(courant) + 1 + len(phrase) > max_car:
            morceaux.append(courant)
            courant = phrase
        else:
            courant = f"{courant} {phrase}" if courant else phrase
    if courant:
        morceaux.append(courant)
    return morceaux
