// Page documents.html (F01/F02, Ouissal). Utilise les fonctions communes de js/main.js.
const form = document.getElementById("form-import");
const boutonImport = document.getElementById("bouton-import");
const messageImport = document.getElementById("message-import");
const messageListe = document.getElementById("message-liste");
const corpsTableau = document.getElementById("liste-documents");
let estAdmin = false;

// ---------- Connexion administrateur (comptes de F05, Anas) ----------

async function verifierAdmin() {
  estAdmin = false;
  if (localStorage.getItem(CLE_JETON)) {
    try {
      const profil = await appelApi("/api/auth/profil");
      if (profil.role === "admin") {
        estAdmin = true;
        document.getElementById("admin-connecte").textContent = `Connecté en administrateur : ${profil.email}`;
      } else {
        // Jeton partagé avec le chat (js/auth.js) : on ne déconnecte pas l'utilisateur, on le prévient.
        afficherMessage(document.getElementById("message-connexion"),
          `Connecté en tant que ${profil.email}, qui n'est pas administrateur.`, "erreur");
      }
    } catch {
      localStorage.removeItem(CLE_JETON);  // jeton expiré ou invalide
    }
  }
  document.getElementById("bloc-connexion").hidden = estAdmin;
  document.getElementById("bloc-import").hidden = !estAdmin;
  chargerDocuments();
}

document.getElementById("form-connexion").addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  const message = document.getElementById("message-connexion");
  const bouton = document.getElementById("bouton-connexion");
  bouton.disabled = true;
  try {
    const rep = await appelApi("/api/auth/connexion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("email").value,
        mot_de_passe: document.getElementById("mot_de_passe").value,
      }),
    });
    localStorage.setItem(CLE_JETON, rep.access_token);
    afficherMessage(message, "");
    await verifierAdmin();
  } catch (e) {
    afficherMessage(message, e.message, "erreur");
  } finally {
    bouton.disabled = false;
  }
});

document.getElementById("bouton-deconnexion").addEventListener("click", () => {
  localStorage.removeItem(CLE_JETON);
  verifierAdmin();
});

// ---------- Liste, import, suppression ----------

async function chargerDocuments() {
  try {
    const documents = await appelApi("/documents");
    afficherMessage(messageListe, "");
    if (documents.length === 0) {
      corpsTableau.innerHTML = '<tr><td colspan="6" class="vide">Aucun document pour l\'instant.</td></tr>';
      return;
    }
    corpsTableau.innerHTML = documents.map((d) => `
      <tr>
        <td><a href="document.html?id=${d.id}">${echapper(d.titre)}</a></td>
        <td>${echapper(d.type)}</td>
        <td>${echapper(d.numero || "—")}</td>
        <td>${formaterDate(d.date_publication)}</td>
        <td>${badgeStatut(d.statut_indexation)}</td>
        <td>${estAdmin ? `<button class="danger" data-id="${d.id}" data-titre="${echapper(d.titre)}">Supprimer</button>` : ""}</td>
      </tr>`).join("");
  } catch (e) {
    corpsTableau.innerHTML = "";
    afficherMessage(messageListe, e.message, "erreur");
  }
}

form.addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  const donnees = new FormData(form);
  // Champs facultatifs vides : on ne les envoie pas (sinon l'API reçoit une chaîne vide).
  for (const nom of ["numero", "date_publication", "source"]) {
    if (!donnees.get(nom)) donnees.delete(nom);
  }

  boutonImport.disabled = true;
  boutonImport.classList.add("chargement");
  afficherMessage(messageImport,
    "Import en cours : extraction des articles puis indexation. Cela peut prendre jusqu'à une minute…", "info");
  try {
    const doc = await appelApi("/documents", { method: "POST", body: donnees });
    let texte = `« ${doc.titre} » importé : ${doc.nb_passages} articles en vigueur`;
    if (doc.nb_abroges_ignores) texte += `, ${doc.nb_abroges_ignores} articles abrogés écartés`;
    if (doc.statut_indexation === "termine") {
      afficherMessage(messageImport, texte + ". Indexation terminée.", "succes");
    } else {
      afficherMessage(messageImport, texte + ", mais l'indexation a échoué : relancer "
        + "python -m backend.rag.scripts.indexer_documents", "erreur");
    }
    form.reset();
    chargerDocuments();
  } catch (e) {
    afficherMessage(messageImport, e.message, "erreur");
    chargerDocuments();  // un import raté apparaît avec le statut « Erreur »
  } finally {
    boutonImport.disabled = false;
    boutonImport.classList.remove("chargement");
  }
});

corpsTableau.addEventListener("click", async (evenement) => {
  const bouton = evenement.target.closest("button.danger");
  if (!bouton) return;
  const titre = bouton.dataset.titre;
  if (!confirm(`Supprimer « ${titre} » ?\nSes articles ne pourront plus être cités par le chatbot.`)) return;
  bouton.disabled = true;
  try {
    await appelApi(`/documents/${bouton.dataset.id}`, { method: "DELETE" });
    await chargerDocuments();  // (cache les anciens messages)
    afficherMessage(messageListe, `« ${titre} » a été supprimé.`, "succes");
  } catch (e) {
    afficherMessage(messageListe, e.message, "erreur");
    bouton.disabled = false;
  }
});

verifierAdmin();
