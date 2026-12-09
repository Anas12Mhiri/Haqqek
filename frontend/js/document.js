// Page document.html (F01/F02, Ouissal). Utilise les fonctions communes de js/main.js.
const id = paramUrl("id");
const message = document.getElementById("message");
const zoneArticles = document.getElementById("articles");
const filtre = document.getElementById("filtre");
const compteur = document.getElementById("compteur");
let articles = [];

// L'API renvoie au plus 500 articles par appel : on charge page par page.
async function chargerTousLesArticles() {
  const tous = [];
  const taille = 500;
  for (let skip = 0; ; skip += taille) {
    const page = await appelApi(`/documents/${id}/passages?skip=${skip}&limit=${taille}`);
    tous.push(...page);
    if (page.length < taille) return tous;
  }
}

function normaliser(t) {
  return t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");  // sans accents
}

function afficherArticles() {
  const recherche = normaliser(filtre.value.trim());
  const visibles = !recherche ? articles : articles.filter((a) =>
    normaliser(a.numero_article || "") === recherche || normaliser(a.texte).includes(recherche));
  compteur.textContent = recherche
    ? `${visibles.length} article(s) sur ${articles.length}`
    : `${articles.length} article(s)`;
  zoneArticles.innerHTML = visibles.length === 0
    ? '<p class="vide">Aucun article ne correspond.</p>'
    : visibles.map((a) => `
      <div class="article">
        <div class="entete">
          <span class="numero">${echapper(libelleArticle(a.numero_article))}</span>
          <span class="meta">page ${a.page ?? "—"} · <a href="source.html?id=${a.id}">fiche</a></span>
        </div>
        <p class="replie">${echapper(a.texte)}</p>
        <button type="button" class="lien-texte">Afficher tout l'article</button>
      </div>`).join("");
}

// Déplier / replier le texte d'un article
zoneArticles.addEventListener("click", (evenement) => {
  const lien = evenement.target.closest(".lien-texte");
  if (!lien) return;
  const replie = lien.previousElementSibling.classList.toggle("replie");
  lien.textContent = replie ? "Afficher tout l'article" : "Réduire";
});

async function charger() {
  if (!id) {
    afficherMessage(message, "Aucun document indiqué dans l'adresse (document.html?id=...).", "erreur");
    return;
  }
  try {
    const doc = await appelApi(`/documents/${id}`);
    document.title = `Haqqek : ${doc.titre}`;
    document.getElementById("titre").textContent = doc.titre;
    document.getElementById("info-type").textContent = doc.type;
    document.getElementById("info-numero").textContent = doc.numero || "—";
    document.getElementById("info-date").textContent = formaterDate(doc.date_publication);
    document.getElementById("info-source").textContent = doc.source || "—";
    document.getElementById("info-nb").textContent = doc.nb_passages;
    document.getElementById("info-statut").innerHTML = badgeStatut(doc.statut_indexation);
    document.getElementById("fiche").hidden = false;

    articles = await chargerTousLesArticles();
    document.getElementById("bloc-articles").hidden = false;
    afficherArticles();
  } catch (e) {
    afficherMessage(message, e.message, "erreur");
  }
}

filtre.addEventListener("input", afficherArticles);
charger();
