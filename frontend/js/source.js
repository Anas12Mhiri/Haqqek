// Page source.html (F01/F02, Ouissal). Utilise les fonctions communes de js/main.js.
const id = paramUrl("id");
const message = document.getElementById("message");

async function charger() {
  if (!id) {
    afficherMessage(message, "Aucune source indiquée dans l'adresse (source.html?id=...).", "erreur");
    return;
  }
  try {
    const p = await appelApi(`/passages/${id}`);
    const libelle = libelleArticle(p.numero_article);
    document.title = `Haqqek : ${libelle}, ${p.document_titre}`;
    document.getElementById("article").textContent = libelle;
    const lien = document.getElementById("lien-document");
    lien.textContent = p.document_titre;
    // Pages admin (Documents, Recherche, fiche du document) : liens montrés seulement à l'administrateur.
    if (await estAdministrateur()) {
      lien.href = `document.html?id=${p.document_id}`;
      document.querySelectorAll("[data-admin]").forEach((el) => (el.hidden = false));
    }
    document.getElementById("date").textContent = formaterDate(p.document_date);
    document.getElementById("source").textContent = p.document_source || "—";
    document.getElementById("page").textContent = p.page ?? "—";
    document.getElementById("texte").textContent = p.texte;
    document.getElementById("fiche").hidden = false;
    document.getElementById("bloc-texte").hidden = false;
  } catch (e) {
    afficherMessage(message, e.message, "erreur");
  }
}

charger();
