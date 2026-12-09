"""Tests de F01 (documents) et F02 (extraction, découpage, recherche sémantique)."""
import pymupdf

from conftest import importer
from backend.rag.ingestion.text_chunker import decouper


# ---------- Extraction ----------

def test_extraction_numeros_et_abroges(pdf_test):
    from backend.rag.ingestion.pdf_extractor import extraire_passages
    p = extraire_passages(str(pdf_test))
    assert [x["numero_article"] for x in p] == ["premier", "2", "2-2", "3", "4"]
    assert [x["abroge"] for x in p] == [False, False, False, True, False]
    assert "Chapitre" not in p[3]["texte"] and "Chapitre" not in p[4]["texte"]


# ---------- Découpage ----------

def test_article_court_non_decoupe():
    assert decouper("Art. 2 - Texte court.") == ["Art. 2 - Texte court."]


def test_article_long_decoupe_sans_perte():
    texte = " ".join(f"Phrase numéro {i} de l'article, assez longue pour remplir." for i in range(80))
    morceaux = decouper(texte, max_car=500)
    assert len(morceaux) > 1
    assert all(len(m) <= 500 for m in morceaux)
    assert " ".join(morceaux).split() == texte.split()  # aucun mot perdu ni dupliqué


def test_phrase_sans_ponctuation_trop_longue():
    texte = "mot " * 400
    morceaux = decouper(texte.strip(), max_car=300)
    assert all(len(m) <= 300 for m in morceaux)
    assert " ".join(morceaux).split() == texte.split()


# ---------- Recherche ----------

CLES = {"passage_id", "document_id", "document", "numero_article", "page", "date", "source", "texte", "score"}


def test_rechercher(client, pdf_test):
    from backend.app.database import SessionLocal
    from backend.rag.retrieval.retriever import rechercher

    doc_id = importer(client, pdf_test).json()["id"]
    db = SessionLocal()
    try:
        res = rechercher(db, "Qui est considéré comme salarié ?", k=2, seuil=0)
        assert 1 <= len(res) <= 2
        assert set(res[0]) == CLES
        assert res[0]["numero_article"] == "2" and res[0]["document"] == "Mini code"
        assert res[0]["score"] >= res[-1]["score"]
        assert "3" not in [r["numero_article"] for r in res]  # l'article abrogé n'est jamais renvoyé

        assert rechercher(db, "Quelle est la capitale du Japon ?", seuil=0.99) == []  # rien de pertinent
        assert rechercher(db, "   ") == []
        r = client.post("/search", json={"question": "Qui est considéré comme salarié ?", "k": 2, "seuil": 0})
        assert r.status_code == 200
        corps = r.json()
        assert corps["nb_resultats"] == len(corps["resultats"]) >= 1
        assert corps["resultats"][0]["numero_article"] == "2"

        r = client.post("/search", json={"question": "Capitale du Japon ?", "seuil": 0.99})
        assert r.status_code == 200 and r.json()["resultats"] == []
        assert client.post("/search", json={"question": ""}).status_code == 422
    finally:
        db.close()
        client.delete(f"/documents/{doc_id}")


# ---------- Documents (F01) : import, consultation, suppression ----------

def test_import_consultation_suppression(client, pdf_test):
    r = importer(client, pdf_test)
    assert r.status_code == 201
    d = r.json()
    assert d["nb_passages"] == 4 and d["nb_abroges_ignores"] == 1
    assert d["statut_indexation"] == "termine"
    from backend.rag.vector_store import chroma_manager as vector_store
    assert vector_store.compter(d["id"]) == 4  # 4 articles courts = 4 vecteurs dans ChromaDB

    assert importer(client, pdf_test).status_code == 409  # doublon refusé

    passages = client.get(f"/documents/{d['id']}/passages").json()
    assert [p["numero_article"] for p in passages] == ["premier", "2", "2-2", "4"]

    detail = client.get(f"/passages/{passages[0]['id']}").json()
    assert detail["document_titre"] == "Mini code" and detail["document_source"] == "test"

    assert client.delete(f"/documents/{d['id']}").status_code == 204
    assert client.get(f"/passages/{passages[0]['id']}").status_code == 404
    assert vector_store.compter(d["id"]) == 0  # vecteurs retirés de ChromaDB


def test_reimport_apres_echec(client, tmp_path):
    vide = tmp_path / "vide.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 72), "Aucun article dans ce PDF.")
    doc.save(vide)
    assert importer(client, vide).status_code == 422  # échec : document en « erreur »
    assert importer(client, vide).status_code == 422  # réimport possible (pas de 409)
    erreurs = [d for d in client.get("/documents").json() if d["titre"] == "Mini code"]
    assert len(erreurs) == 1  # l'ancien document raté a été remplacé, pas empilé
    client.delete(f"/documents/{erreurs[0]['id']}")


def test_erreurs(client, tmp_path):
    fake = tmp_path / "a.txt"
    fake.write_text("pas un pdf")
    assert importer(client, fake, nom="a.txt").status_code == 400
    assert client.get("/documents/999999").status_code == 404


def test_import_et_suppression_reserves_aux_admins(client, pdf_test):
    with open(pdf_test, "rb") as f:
        r = client.post("/documents", files={"fichier": ("a.pdf", f, "application/pdf")},
                        data={"titre": "x", "type": "code"}, headers={"Authorization": ""})
    assert r.status_code == 401  # sans connexion
    client.post("/api/auth/inscription", json={"nom": "U", "email": "u@test.tn", "mot_de_passe": "motdepasse1"})
    jeton = client.post("/api/auth/connexion", json={"email": "u@test.tn", "mot_de_passe": "motdepasse1"}).json()
    simple = {"Authorization": f"Bearer {jeton['access_token']}"}
    assert client.delete("/documents/1", headers=simple).status_code == 403  # utilisateur simple
    assert client.get("/documents", headers=simple).status_code == 200  # la consultation reste ouverte
