# Corpus juridique

Textes juridiques (PDF) importés dans Haqqek via `POST /documents` (ou la page `frontend/documents.html`).

| Fichier | Texte | Version | Source |
|---|---|---|---|
| `code_du_travail.pdf` | Code du travail (loi n° 66-27 du 30 avril 1966) | révisée au 15 juillet 1996 | NATLEX (OIT) |

Règles :
- Un PDF = un seul texte juridique, avec du texte sélectionnable (pas un scan), en français.
- Indiquer la version du texte (date de mise à jour) dans le champ `source` à l'import.
- Les articles abrogés (entre crochets dans ce PDF) sont écartés à l'import.

À ajouter : Code des obligations et des contrats, Code de la consommation (PDF à récupérer sur legislation.tn).

Les fichiers gérés par l'API ne sont pas ici : PDF importés dans `backend/uploads/`, vecteurs dans
`backend/chroma_data/` (tous deux ignorés par Git).
