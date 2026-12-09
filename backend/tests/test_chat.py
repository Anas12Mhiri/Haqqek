"""Tests de la liaison du chat (routes/chat.py) : recherche F02 + chat F03/F04 + base F05.
Le LLM est remplacé par un faux : aucun appel réseau."""
from conftest import importer


class FauxLLM:
    def __init__(self, reponse="Est salarié toute personne qui travaille pour un employeur [S1].", panne=False):
        self.reponse, self.panne, self.messages = reponse, panne, None

    async def generate(self, messages, *, temperature, max_tokens):
        from backend.app.chat import LLMUnavailableError
        self.messages = messages
        if self.panne:
            raise LLMUnavailableError("LLM en panne")
        return self.reponse


def _service(llm, seuil=0.0):
    from backend.app.chat import ChatService, ChatSettings
    from backend.app.routes.chat import DepotSQL, RechercheSemantique
    s = ChatSettings(min_similarity=seuil)
    return lambda: ChatService(retriever=RechercheSemantique(), llm=llm, repository=DepotSQL(), settings=s)


def _compte(client, email):
    client.post("/api/auth/inscription", json={"nom": "Test", "email": email, "mot_de_passe": "motdepasse1"})
    jeton = client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": "motdepasse1"}).json()
    entetes = {"Authorization": f"Bearer {jeton['access_token']}"}
    conv = client.post("/api/conversations/", json={}, headers=entetes).json()
    return entetes, conv["id"]


def test_chat_de_bout_en_bout(client, pdf_test):
    from backend.app.main import app
    from backend.app.routes.chat import get_chat_service

    doc_id = importer(client, pdf_test).json()["id"]
    entetes, conv_id = _compte(client, "a@test.tn")
    llm = FauxLLM()
    app.dependency_overrides[get_chat_service] = _service(llm)
    try:
        # 1. Réponse fondée, avec source vérifiée et enregistrée
        r = client.post("/api/chat", json={"conversation_id": conv_id, "question": "Qui est considéré comme salarié ?"},
                        headers=entetes)
        assert r.status_code == 200, r.text
        rep = r.json()  # même format que les messages de l'historique
        assert rep["auteur"] == "assistant" and rep["est_refus"] is False
        assert rep["sources"][0]["numero_article"] == "2" and rep["sources"][0]["texte"].startswith("Art. 2")
        assert "avis juridique" in rep["contenu"]  # rappel « pas un conseil juridique »
        assert "Mini code" in llm.messages[0]["content"]  # les passages F02 sont bien dans le prompt

        msgs = client.get(f"/api/conversations/{conv_id}/messages", headers=entetes).json()
        assert [m["auteur"] for m in msgs] == ["utilisateur", "assistant"]
        assert msgs[1]["sources"][0]["numero_article"] == "2"  # SOURCE_MESSAGE enregistrée
        conv = client.get(f"/api/conversations/{conv_id}", headers=entetes).json()
        assert conv["titre"] == "Qui est considéré comme salarié ?"

        pid = rep["sources"][0]["passage_id"]
        detail = client.get(f"/api/chat/messages/{rep['id']}/sources/{pid}", headers=entetes)
        assert detail.status_code == 200 and detail.json()["document_titre"] == "Mini code"

        # 2. Isolation : un autre utilisateur ne voit ni la conversation ni la source
        autre, _ = _compte(client, "b@test.tn")
        assert client.post("/api/chat", json={"conversation_id": conv_id, "question": "Salarié ?"},
                           headers=autre).status_code == 404
        assert client.get(f"/api/chat/messages/{rep['id']}/sources/{pid}",
                          headers=autre).status_code == 404

        # 3. Citation inventée ([S9]) : refus « sans_citation »
        app.dependency_overrides[get_chat_service] = _service(FauxLLM("Réponse inventée [S9]."))
        rep = client.post("/api/chat", json={"conversation_id": conv_id, "contenu": "Qui est salarié selon le code ?"},
                          headers=entetes).json()
        assert rep["est_refus"] and rep["sources"] == []

        # 4. Hors corpus (seuil non atteint) : refus sans appeler le LLM
        llm = FauxLLM()
        app.dependency_overrides[get_chat_service] = _service(llm, seuil=0.99)
        rep = client.post("/api/chat", json={"conversation_id": conv_id, "contenu": "Quelle est la capitale du Japon ?"},
                          headers=entetes).json()
        assert rep["est_refus"] and llm.messages is None  # hors corpus : le LLM n'est pas appelé

        # 5. LLM indisponible : 503 avec un message clair
        app.dependency_overrides[get_chat_service] = _service(FauxLLM(panne=True))
        r = client.post("/api/chat", json={"conversation_id": conv_id, "question": "Qui est considéré comme salarié ?"},
                        headers=entetes)
        assert r.status_code == 503 and "indisponible" in r.json()["detail"]

        # 6. Sans connexion : 401
        assert client.post("/api/chat", json={"conversation_id": conv_id, "question": "x"},
                           headers={"Authorization": ""}).status_code == 401
    finally:
        app.dependency_overrides.clear()
        client.delete(f"/documents/{doc_id}")
