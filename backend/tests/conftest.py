import os
import tempfile

# Les tests utilisent une base SQLite jetable, jamais MySQL.
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")
# ... un ChromaDB et un dossier d'upload jetables, jamais backend/chroma_data ni backend/uploads.
# (« backend » est importable grâce à pythonpath dans backend/pytest.ini)
os.environ["CHROMA_DIR"] = tempfile.mkdtemp()
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()

import pymupdf  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TEXTE = (
    "Article premier - Le present code regle les relations de travail.\n"
    "Art. 2 - Est salarie toute personne qui travaille pour un employeur.\n"
    "Art. 2-2 : Un sous-article doit garder son numero complet 2-2.\n"
    "[Art. 3 - Cet article est abroge et ne doit jamais etre conserve.]\n"
    "Chapitre II. Titre de chapitre a ne pas inclure\n"
    "Art. 4 - Quatrieme article, apres le chapitre, bien en vigueur.\n"
)


@pytest.fixture()
def pdf_test(tmp_path):
    """Petit PDF : 4 articles en vigueur, 1 abrogé, 1 titre de chapitre."""
    chemin = tmp_path / "mini_code.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 72), TEXTE, fontsize=10)
    doc.save(chemin)
    return chemin


ADMIN = {"email": "admin@test.tn", "mot_de_passe": "admin-test-2026"}


def _creer_admin():
    from backend.app.auth import hash_password
    from backend.app.database import SessionLocal
    from backend.app.models import Utilisateur
    db = SessionLocal()
    try:
        if not db.query(Utilisateur).filter(Utilisateur.email == ADMIN["email"]).first():
            db.add(Utilisateur(nom="Admin", email=ADMIN["email"], role="admin",
                               mot_de_passe_hash=hash_password(ADMIN["mot_de_passe"])))
            db.commit()
    finally:
        db.close()


@pytest.fixture()
def client():
    """Client connecté en administrateur (requis pour importer et supprimer des documents)."""
    from backend.app.main import app
    with TestClient(app) as c:
        _creer_admin()
        jeton = c.post("/api/auth/connexion", json=ADMIN).json()["access_token"]
        c.headers["Authorization"] = f"Bearer {jeton}"
        yield c


def importer(client, chemin, nom="mini_code.pdf"):
    with open(chemin, "rb") as f:
        return client.post(
            "/documents", files={"fichier": (nom, f, "application/pdf")},
            data={"titre": "Mini code", "type": "code", "numero": "00-01",
                  "date_publication": "2000-01-01", "source": "test"})
