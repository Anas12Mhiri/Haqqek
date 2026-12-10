"""Calibrage du seuil de pertinence (F02, étape 5).
Compare le meilleur score des questions DANS le corpus et HORS corpus.
Lancer depuis la racine du projet (Haqqek/), MySQL démarré :  python -m backend.rag.scripts.calibrer_seuil
"""
from backend.app.database import SessionLocal
from backend.rag.retrieval.retriever import SEUIL_PAR_DEFAUT, rechercher

# (question, document attendu, articles attendus). Le document est un mot de son titre (en minuscules) :
# les numéros d'articles se répètent d'un texte à l'autre ("Art. 2" existe dans plusieurs codes).
DANS_CORPUS = [
    # Code du travail
    ("Comment sont payées les heures supplémentaires ?", "travail", {"90"}),
    ("Quelle est la durée de la période d'essai ?", "travail", {"18"}),
    ("L'employeur doit-il donner un jour de repos par semaine ?", "travail", {"95"}),
    ("Combien de jours de congé payé ai-je par an ?", "travail", {"113", "112"}),
    ("Quelle indemnité reçoit un travailleur licencié ?", "travail", {"22", "371"}),
    # Décret-loi 2011-88 (associations)
    ("Comment constituer une association ?", "associations", {"10", "11"}),
    ("Une association peut-elle recevoir des dons de l'étranger ?", "associations", {"35", "34"}),
    # Code pénal
    ("Quelle est la peine pour un vol ?", "pénal", {"258", "260", "261", "263", "264"}),
    ("Quelle est la peine pour un meurtre avec préméditation ?", "pénal", {"201", "204"}),
    ("Quelle est la sanction pour la diffamation ?", "pénal", {"245", "247"}),
    # Code des obligations et des contrats
    ("Quelles sont les conditions de validité d'un contrat ?", "obligations", {"2"}),
    ("Quel est le délai de prescription des obligations ?", "obligations", {"402", "389"}),
    ("Le vendeur peut-il refuser de livrer la chose vendue ?", "obligations", {"600", "601"}),
    # Loi de finances 2026
    ("Quel avantage fiscal pour l'achat d'une voiture par un Tunisien résidant à l'étranger ?",
     "finances", {"55"}),
]
# Questions sans réponse dans le corpus (dont des questions juridiques sur des textes non importés)
HORS_CORPUS = [
    "Comment obtenir un passeport ?",
    "Comment obtenir la garde des enfants après un divorce ?",
    "Comment passer le permis de conduire ?",
    "Comment s'inscrire à l'université ?",
    "Comment préparer un couscous ?",
    "Quelle est la capitale du Japon ?",
    "Quel est le prix du ticket de métro à Tunis ?",
]
# Pour information : le corpus est en français
ARABE = ["ما هي مدة العطلة السنوية الخالصة الأجر؟", "كيف يتم خلاص الساعات الإضافية؟"]


def meilleur(db, q):
    res = rechercher(db, q, k=5, seuil=0)  # seuil=0 : on veut voir tous les scores
    return (res[0]["score"] if res else 0.0,
            [(r["document"].lower(), r["numero_article"]) for r in res])


def court(arts):  # [("code pénal", "261"), ...] -> ["pénal 261", ...]
    return [f"{d.split()[-1]} {n}" for d, n in arts[:3]]


db = SessionLocal()
dans, hors = [], []

print(f"{'Question':58} {'Score':>6}  Top 3 / rang de l'article attendu")
print("-- DANS LE CORPUS --")
for q, doc, attendus in DANS_CORPUS:
    s, arts = meilleur(db, q)
    dans.append(s)
    rang = next((i + 1 for i, (d, n) in enumerate(arts) if doc in d and n in attendus), None)
    print(f"{q[:58]:58} {s:6.3f}  {court(arts)}  attendu {doc} {sorted(attendus)} -> "
          + (f"rang {rang}" if rang else "ABSENT du top 5"))

print("-- HORS CORPUS --")
for q in HORS_CORPUS:
    s, arts = meilleur(db, q)
    hors.append(s)
    print(f"{q[:58]:58} {s:6.3f}  {court(arts)}")

print("-- ARABE (information) --")
for q in ARABE:
    s, arts = meilleur(db, q)
    print(f"{q[:58]:58} {s:6.3f}  {court(arts)}")

db.close()
mini, maxi = min(dans), max(hors)
print(f"\nPlus petit score DANS le corpus : {mini:.3f}")
print(f"Plus grand score HORS corpus    : {maxi:.3f}")
if mini > maxi:
    print(f"Séparables. Seuil conseillé (milieu) : {(mini + maxi) / 2:.3f}  (actuel : {SEUIL_PAR_DEFAUT})")
else:
    print("NON séparables : un seul seuil ne suffit pas, il faut accepter des erreurs.")
