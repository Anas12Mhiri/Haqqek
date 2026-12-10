# Corpus juridique

Textes juridiques (PDF) importés dans Haqqek via `POST /documents` (ou la page `frontend/documents.html`).

| Fichier | Texte | Version | Source | Articles en vigueur |
|---|---|---|---|---|
| `code_du_travail.pdf` | Code du travail (loi n° 66-27 du 30 avril 1966) | révisée au 15 juillet 1996 | NATLEX (OIT) | 478 (34 abrogés écartés) |
| `1410083987.pdf` | Décret-loi n° 2011-88 du 24 septembre 2011, portant organisation des associations | texte publié | JORT n° 74 du 30 septembre 2011 | 49 |
| `Loi2025_17-1.pdf` | Loi n° 2025-17 du 12 décembre 2025, portant loi de finances pour l'année 2026 | texte publié | JORT n° 148 du 12 décembre 2025 | 110 |
| `CODE-COC.pdf` | Code des obligations et des contrats | édition 2015 | Imprimerie Officielle (IORT) | 1 399 (7 abrogés écartés) |
| `Tunisia_Crim-Fr.pdf` | Code pénal | édition 2010 | Imprimerie Officielle (IORT) | 329 (24 abrogés écartés) |

Total : 2 365 articles, 2 430 morceaux dans ChromaDB. Seuil de pertinence recalibré sur ces 5 textes : **0.846**
(`python -m backend.rag.scripts.calibrer_seuil`).

Règles :
- Un PDF = un seul texte juridique, avec du texte sélectionnable (pas un scan), en français.
- Indiquer la version du texte (date de mise à jour) dans le champ `source` à l'import.
- Les articles abrogés sont écartés à l'import : entre crochets (`[Art. 276 - ...]`, Code du travail) ou
  `Article 405 (Abrogé par ...)` / `Articles 110 à 113 (Abrogés ...)` (codes de l'IORT).
- La loi de promulgation placée avant un code (« Article premier - Les textes ci-après sont promulgués... »)
  est écartée ; les articles d'autres lois recopiés avec la mention `(nouveau)` restent dans l'article qui
  les contient (lois de finances).
- Avant d'importer un nouveau PDF : faire un essai d'extraction (`extraire_passages()`), puis relancer
  `calibrer_seuil` avec des questions sur ce texte.

Non importés (non commités) :

| Texte | Raison |
|---|---|
| Constitution de 1959 | abrogée (remplacée en 2014 puis en 2022) : prendre la Constitution de 2022 |
| Loi n° 2000-83 (commerce électronique) | police mal encodée dans le PDF : texte illisible, 0 article extrait |
| Code des droits et procédures fiscaux 2024 | le PDF contient aussi les textes d'application et connexes (plusieurs textes, 55 doublons) |

À ajouter : Code de la consommation (loi n° 92-117), Constitution de 2022 (PDF à récupérer sur legislation.tn).

Les fichiers gérés par l'API ne sont pas ici : PDF importés dans `backend/uploads/`, vecteurs dans
`backend/chroma_data/` (tous deux ignorés par Git).
