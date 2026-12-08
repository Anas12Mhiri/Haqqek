"""Essai rapide : la question la plus proche doit être le bon passage.
Lancer depuis la racine du projet (Haqqek/) :  python -m backend.rag.scripts.essai_embeddings
"""
import numpy as np

from backend.rag.embeddings.embedding_model import embed_passages, embed_question

passages = [
    "Art. 14 bis - Le préavis de rupture du contrat de travail à durée indéterminée est fixé par la convention collective.",
    "Art. 112 - Tout salarié a droit, chaque année, à un congé payé à la charge de l'employeur.",
    "Art. 90 - Sont considérées comme heures supplémentaires les heures de travail effectuées au-delà de la durée légale.",
    "Pour préparer un couscous, faites cuire la semoule à la vapeur avec des légumes et de la viande.",
]
questions = [
    "Quelle est la durée du préavis en cas de licenciement ?",
    "Combien de jours de congé payé ai-je par an ?",
    "ما هي مدة العطلة السنوية الخالصة الأجر؟",
    "Quelle est la capitale du Japon ?",
]

P = np.array(embed_passages(passages))
for q in questions:
    scores = P @ np.array(embed_question(q))
    best = int(scores.argmax())
    print(f"\nQ : {q}")
    for i, s in enumerate(scores):
        print(f"   {s:.3f}  {'<-- meilleur' if i == best else '            '}  {passages[i][:60]}")