"""Calibrage du seuil de pertinence (F02, étape 5).
Compare le meilleur score des questions DANS le corpus et HORS corpus.
Lancer depuis la racine du projet (Haqqek/), MySQL démarré :  python -m backend.rag.scripts.calibrer_seuil
"""
from backend.app.database import SessionLocal
from backend.rag.retrieval.retriever import SEUIL_PAR_DEFAUT, rechercher

# (question, articles attendus) : questions auxquelles le Code du travail répond
DANS_CORPUS = [
    ("Comment sont payées les heures supplémentaires ?", {"90"}),
    ("Quelle est la durée de la période d'essai ?", {"18"}),
    ("L'employeur doit-il donner un jour de repos par semaine ?", {"95"}),
    ("Combien de jours de congé payé ai-je par an ?", {"113", "112"}),
    ("Quelle indemnité reçoit un travailleur licencié ?", {"22", "371"}),
]
# Questions sans réponse dans le corpus (dont 2 juridiques, plus difficiles)
HORS_CORPUS = [
    "Quelle est la peine pour un vol de voiture ?",
    "Comment obtenir la garde des enfants après un divorce ?",
    "Quel est le taux de la TVA en Tunisie ?",
    "Comment préparer un couscous ?",
    "Quelle est la capitale du Japon ?",
]
# Pour information : le corpus est en français
ARABE = ["ما هي مدة العطلة السنوية الخالصة الأجر؟", "كيف يتم خلاص الساعات الإضافية؟"]


def meilleur(db, q):
    res = rechercher(db, q, k=5, seuil=0)  # seuil=0 : on veut voir tous les scores
    return res[0]["score"] if res else 0.0, [r["numero_article"] for r in res]


db = SessionLocal()
dans, hors = [], []

print(f"{'Question':58} {'Score':>6}  Top 3 / rang de l'article attendu")
print("-- DANS LE CORPUS --")
for q, attendus in DANS_CORPUS:
    s, arts = meilleur(db, q)
    dans.append(s)
    rang = next((i + 1 for i, a in enumerate(arts) if a in attendus), None)
    print(f"{q[:58]:58} {s:6.3f}  {arts[:3]}  attendu {sorted(attendus)} -> "
          + (f"rang {rang}" if rang else "ABSENT du top 5"))

print("-- HORS CORPUS --")
for q in HORS_CORPUS:
    s, arts = meilleur(db, q)
    hors.append(s)
    print(f"{q[:58]:58} {s:6.3f}  {arts[:3]}")

print("-- ARABE (information) --")
for q in ARABE:
    s, arts = meilleur(db, q)
    print(f"{q[:58]:58} {s:6.3f}  {arts[:3]}")

db.close()
mini, maxi = min(dans), max(hors)
print(f"\nPlus petit score DANS le corpus : {mini:.3f}")
print(f"Plus grand score HORS corpus    : {maxi:.3f}")
if mini > maxi:
    print(f"Séparables. Seuil conseillé (milieu) : {(mini + maxi) / 2:.3f}  (actuel : {SEUIL_PAR_DEFAUT})")
else:
    print("NON séparables : un seul seuil ne suffit pas, il faut accepter des erreurs.")
