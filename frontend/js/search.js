// Page search.html (F01/F02, Ouissal). Utilise les fonctions communes de js/main.js.
const form = document.getElementById("form-recherche");
const bouton = document.getElementById("bouton-recherche");
const message = document.getElementById("message");
const blocResultats = document.getElementById("bloc-resultats");
const zoneResultats = document.getElementById("resultats");

function carteResultat(r) {
  return `
    <div class="article">
      <div class="entete">
        <span>
          <span class="numero">${echapper(libelleArticle(r.numero_article))}</span>
          · ${echapper(r.document)}
        </span>
        <span class="score" title="Similarité entre la question et l'article">score ${r.score.toFixed(3)}</span>
      </div>
      <div class="meta">
        page ${r.page ?? "—"} · ${formaterDate(r.date)} · ${echapper(r.source || "source non renseignée")}
        · <a href="source.html?id=${r.passage_id}">fiche de la source</a>
      </div>
      <p class="replie">${echapper(r.texte)}</p>
      <button type="button" class="lien-texte">Afficher tout l'article</button>
    </div>`;
}

form.addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  const question = document.getElementById("question").value.trim();
  if (!question) return;
  const corps = {
    question,
    k: Number(document.getElementById("k").value) || 5,
    seuil: Number(document.getElementById("seuil").value),
  };

  bouton.disabled = true;
  bouton.classList.add("chargement");
  afficherMessage(message, "");
  try {
    const rep = await appelApi("/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corps),
    });
    blocResultats.hidden = false;
    if (rep.nb_resultats === 0) {
      document.getElementById("titre-resultats").textContent = "Aucun résultat";
      zoneResultats.innerHTML = `<p class="vide">Aucun article n'atteint le seuil de ${rep.seuil}.
        Le chatbot refuserait de répondre à cette question.</p>`;
    } else {
      document.getElementById("titre-resultats").textContent =
        `${rep.nb_resultats} article(s) pertinent(s)`;
      zoneResultats.innerHTML = rep.resultats.map(carteResultat).join("");
    }
  } catch (e) {
    blocResultats.hidden = true;
    afficherMessage(message, e.message, "erreur");
  } finally {
    bouton.disabled = false;
    bouton.classList.remove("chargement");
  }
});

// Déplier / replier le texte d'un article
zoneResultats.addEventListener("click", (evenement) => {
  const lien = evenement.target.closest(".lien-texte");
  if (!lien) return;
  const texte = lien.previousElementSibling;
  const replie = texte.classList.toggle("replie");
  lien.textContent = replie ? "Afficher tout l'article" : "Réduire";
});

// Entrée = rechercher (Maj+Entrée = retour à la ligne)
document.getElementById("question").addEventListener("keydown", (evenement) => {
  if (evenement.key === "Enter" && !evenement.shiftKey) {
    evenement.preventDefault();
    form.requestSubmit();
  }
});
