# Haqqek : documents juridiques (F01) et recherche sémantique (F02)

Responsable : Ouissal.

| Partie | Fichiers |
|---|---|
| Routes (F01 + `/search`) et schémas | `backend/app/routes/documents.py` |
| Logique F01 (import, consultation, suppression) | `backend/rag/pipeline.py` |
| Modèles `Document`, `Passage` | `backend/app/models.py` (fichier d'Anas) |
| Extraction et découpage | `backend/rag/ingestion/pdf_extractor.py`, `backend/rag/ingestion/text_chunker.py` |
| Vecteurs et ChromaDB | `backend/rag/embeddings/embedding_model.py`, `backend/rag/vector_store/chroma_manager.py` |
| Indexation / recherche | `backend/rag/pipeline.py` (`indexer_passages`), `backend/rag/retrieval/retriever.py` (`rechercher`) |
| Scripts | `backend/rag/scripts/` |
| Pages | `frontend/documents.html`, `document.html`, `search.html`, `source.html` (+ `css/documents.css`, `js/`) |
| Tests | `backend/tests/test_rag.py` |

- **F01** : importer un texte juridique (PDF), le découper en articles, le consulter, le supprimer.
- **F02** : retrouver les articles les plus proches d'une question (vecteurs `intfloat/multilingual-e5-small` + ChromaDB).

## Installation

Depuis la racine `Haqqek/` :

```bash
pip install -r backend/requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu   # version CPU, évite plusieurs Go de CUDA
pip install sentence-transformers chromadb numpy
```

Au premier lancement, le modèle est téléchargé (environ 470 Mo, une seule fois).

## Lancement

MySQL doit être démarré (base `haqqek`). Depuis la racine `Haqqek/` :

```bash
python -m uvicorn backend.app.main:app --reload
```

Puis `http://127.0.0.1:8000/docs` pour tester chaque endpoint.
La 1re recherche après le démarrage prend environ 5 à 10 s (chargement du modèle) ; les suivantes sont rapides.

## Endpoints

| Méthode | Chemin | Rôle | Codes |
|---|---|---|---|
| `POST` | `/documents` | Importer un PDF (extraction + indexation) | 201, 400, 409, 422 |
| `GET` | `/documents` | Lister les documents | 200 |
| `GET` | `/documents/{id}` | Détail d'un document | 200, 404 |
| `GET` | `/documents/{id}/passages` | Articles d'un document (paginés) | 200, 404 |
| `DELETE` | `/documents/{id}` | Supprimer un document, ses articles et ses vecteurs | 204, 404 |
| `GET` | `/passages/{id}` | Un article + infos de son document (écran « source ») | 200, 404 |
| `POST` | `/search` | Recherche sémantique (sans le chatbot) | 200, 422 |

> ⚠️ `POST /documents` et `DELETE /documents/{id}` ne sont **pas encore protégés**.
> Ils seront réservés aux administrateurs (`require_admin`) dès que l'authentification d'Anas (F05) sera prête.

---

### `POST /documents` : importer un texte

Formulaire `multipart/form-data` :

| Champ | Obligatoire | Exemple |
|---|---|---|
| `fichier` | oui | `code_du_travail.pdf` (PDF texte, pas un scan) |
| `titre` | oui | `Code du travail` |
| `type` | oui | `loi`, `code`, `decret`, `texte_reglementaire` |
| `numero` | non | `66-27` |
| `date_publication` | non | `1966-04-30` (format AAAA-MM-JJ) |
| `source` | non | `NATLEX (OIT) - texte révisé au 15 juillet 1996` |

Ce qui se passe :
1. Le PDF est enregistré dans `backend/uploads/` ; le document est créé avec `statut_indexation = "en_attente"`.
2. Les articles sont extraits. **Les articles abrogés sont écartés** (jamais conservés ni indexés).
3. Les articles sont transformés en vecteurs et rangés dans ChromaDB ; le statut passe à `"termine"` (ou `"erreur"`).

Réponse `201` : le document, plus `nb_passages` (articles conservés) et `nb_abroges_ignores`.

| Code | Cas |
|---|---|
| `400` | Le fichier n'est pas un PDF |
| `409` | Un document avec le même `titre` et `numero` existe déjà (le supprimer d'abord). Exception : s'il est en `"erreur"`, il est remplacé. |
| `422` | Aucun article trouvé (PDF scanné ou format non reconnu) ; le document passe en `"erreur"` |

Exemple avec curl :

```bash
curl -X POST http://127.0.0.1:8000/documents \
  -F "fichier=@code_du_travail.pdf" -F "titre=Code du travail" -F "type=code" \
  -F "numero=66-27" -F "date_publication=1966-04-30" \
  -F "source=NATLEX (OIT) - texte révisé au 15 juillet 1996"
```

### `GET /documents` et `GET /documents/{id}`

```json
{
  "id": 1,
  "titre": "Code du travail",
  "type": "code",
  "numero": "66-27",
  "date_publication": "1966-04-30",
  "source": "NATLEX (OIT) - texte révisé au 15 juillet 1996",
  "statut_indexation": "termine",
  "nb_passages": 478,
  "nb_abroges_ignores": 0
}
```

`GET /documents` renvoie la liste (du plus récent au plus ancien), sans `nb_passages` ni `nb_abroges_ignores`.
Dans `GET /documents/{id}`, `nb_abroges_ignores` vaut toujours 0 : ce nombre n'est donné qu'à l'import.

### `GET /documents/{id}/passages?skip=0&limit=100`

Articles du document dans l'ordre du texte. `limit` : de 1 à 500 (100 par défaut).

```json
[
  {
    "id": 1,
    "document_id": 1,
    "numero_article": "premier",
    "page": 1,
    "texte": "Article premier - Le présent Code s'applique aux établissements de l'industrie, ..."
  }
]
```

`numero_article` est **toujours du texte** : `"premier"`, `"14 bis"`, `"21-2"`…

### `DELETE /documents/{id}`

Supprime le document, ses articles (en base), ses vecteurs (ChromaDB) et son PDF. Réponse `204` sans contenu.
Après la suppression, ses articles ne sortent plus jamais dans la recherche.

### `GET /passages/{id}` : détail d'une source

Pour afficher la source citée par le chatbot :

```json
{
  "id": 2,
  "document_id": 1,
  "numero_article": "2",
  "page": 1,
  "texte": "Art. 2 - Sont considérés comme établissements industriels, notamment: ...",
  "document_titre": "Code du travail",
  "document_date": "1966-04-30",
  "document_source": "NATLEX (OIT) - texte révisé au 15 juillet 1996"
}
```

### `POST /search` : recherche sémantique

Corps JSON :

| Champ | Défaut | Contrainte |
|---|---|---|
| `question` | obligatoire | 1 à 1000 caractères |
| `k` | `5` | nombre maximum de résultats, de 1 à 20 |
| `seuil` | `0.846` | score minimum, de 0 à 1 |

```json
{ "question": "Combien de jours de congé payé par an ?", "k": 2 }
```

Réponse :

```json
{
  "question": "Combien de jours de congé payé par an ?",
  "seuil": 0.846,
  "nb_resultats": 2,
  "resultats": [
    {
      "passage_id": 150,
      "document_id": 1,
      "document": "Code du travail",
      "numero_article": "113",
      "page": 32,
      "date": "1966-04-30",
      "source": "NATLEX (OIT) - texte révisé au 15 juillet 1996",
      "texte": "Art. 113 : Tout travailleur qui, au cours de l'année de référence, ...",
      "score": 0.8862
    }
  ]
}
```

- Résultats triés du plus pertinent au moins pertinent ; un article n'apparaît qu'une fois.
- `texte` est **l'article entier**, même si seul un morceau a été trouvé.
- **`resultats` vide = aucun article assez proche** : le chatbot doit refuser de répondre.

```json
{ "question": "Comment préparer un couscous ?", "seuil": 0.846, "nb_resultats": 0, "resultats": [] }
```

## Pour le chatbot (Omar) : appeler la recherche en Python

`/chat` n'a pas besoin de passer par `POST /search` : il appelle directement la fonction.

```python
from backend.rag.retrieval.retriever import rechercher

resultats = rechercher(db, question)   # k=5, seuil=0.846 par défaut : ne pas les coder en dur
if not resultats:
    ...  # refuser : « Je ne trouve pas de texte juridique pertinent pour cette question. »
```

Chaque résultat est un `dict` avec les mêmes clés que dans `POST /search`
(`passage_id`, `document_id`, `document`, `numero_article`, `page`, `date`, `source`, `texte`, `score`).
`date` est un objet `datetime.date` (ou `None`) ; FastAPI le convertit en texte dans une réponse JSON.
Pour enregistrer une source citée, garder `passage_id` : `GET /passages/{id}` redonne tout le détail.

## Frontend (`frontend/`)

HTML, CSS et JavaScript simples, sans framework ni installation. L'API doit tourner sur `http://127.0.0.1:8000`
(adresse modifiable en haut de `js/main.js`). Ouvrir `frontend/documents.html` dans le navigateur (double-clic).

| Page | Rôle |
|---|---|
| `documents.html` (admin) | Importer un PDF, lister les documents (avec leur statut), supprimer |
| `document.html?id=` | Fiche d'un document et ses articles, avec un filtre (numéro ou mot, sans tenir compte des accents) |
| `search.html` | Tester la recherche sémantique (question, nombre de résultats, seuil) |
| `source.html?id=` | Fiche d'une source (`passage_id`) : article, texte, date, source, page. **Le chatbot peut y renvoyer.** |

Pour l'authentification (F05) : ajouter le jeton dans `entetesAuth()` de `js/main.js` ; tous les appels l'enverront.

## Scripts utiles

Depuis la racine `Haqqek/` :

| Commande | Rôle |
|---|---|
| `python -m backend.rag.scripts.indexer_documents` | Indexe les documents déjà en base mais pas indexés (statut ≠ `termine`) |
| `python -m backend.rag.scripts.calibrer_seuil` | Compare les scores de questions dans et hors corpus pour choisir le seuil |
| `python -m backend.rag.scripts.essai_embeddings` | Essai rapide du modèle (sans base de données) |

## Tests

Depuis la racine `Haqqek/` :

```bash
python -m pytest backend/tests -q
```

Résultat attendu : `8 passed`. Les tests utilisent une base SQLite, un ChromaDB et un dossier d'upload **jetables** : ils ne touchent jamais MySQL, `chroma_data/` ni `uploads/`.

## Choix et limites (pour le rapport)

| Sujet | Choix / limite |
|---|---|
| Articles abrogés | Écartés à l'import (entre crochets dans le PDF du Code du travail) : jamais cités |
| Articles longs | Découpés en morceaux d'au plus 1500 caractères (limite du modèle : 512 tokens), **seulement dans ChromaDB** ; en base, l'article reste entier |
| Seuil `0.846` | Calibré sur 5 textes (2 365 articles) : questions du corpus ≥ 0.847, hors corpus ≤ 0.844. Marge très faible (0.003) : une question hors sujet peut passer, ou une bonne question être refusée. À recalibrer après chaque nouveau texte |
| Questions en arabe | Le bon article est souvent trouvé, mais le score (≈ 0.80) reste sous le seuil : **refusées** (le corpus est en français) |
| Recherche ChromaDB | Approximative par nature (HNSW) ; réglée à `ef_search=1000` pour être quasi exhaustive sur notre corpus |
| Corpus actuel | Code du travail (loi n° 66-27), version révisée au 15 juillet 1996 : 478 articles en vigueur |
