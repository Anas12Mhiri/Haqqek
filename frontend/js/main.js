// Fonctions communes du frontend (appels à l'API, messages, échappement du texte).
// Écrit pour les pages documents (F01) et recherche (F02) ; réutilisable par toutes les pages.

// Pages servies par l'API (http://127.0.0.1:8000/documents.html) : même adresse. Ouvertes en fichier : port 8000.
const API_URL = location.protocol.startsWith("http") ? location.origin : "http://127.0.0.1:8000";

// Jeton de connexion (F05, Anas : POST /api/auth/connexion), gardé dans le navigateur.
const CLE_JETON = "haqqek_token";  // même clé que js/auth.js (Anas) : une seule connexion pour tout le site

function entetesAuth() {
  const jeton = localStorage.getItem(CLE_JETON);
  return jeton ? { Authorization: "Bearer " + jeton } : {};
}

// Vrai si l'utilisateur connecté est administrateur (profil F05 d'Anas).
async function estAdministrateur() {
  if (!localStorage.getItem(CLE_JETON)) return false;
  try {
    const profil = await appelApi("/api/auth/profil");
    return profil.role === "admin";
  } catch {
    return false;
  }
}

// Appelle l'API et renvoie le JSON. En cas d'erreur, lève une Error avec un message lisible.
async function appelApi(chemin, options = {}) {
  let reponse;
  try {
    reponse = await fetch(API_URL + chemin, {
      ...options,
      headers: { ...entetesAuth(), ...(options.headers || {}) },
    });
  } catch {
    throw new Error("API injoignable. Lance-la depuis la racine du projet : python -m uvicorn backend.app.main:app --reload");
  }
  if (reponse.status === 204) return null;
  const corps = await reponse.json().catch(() => null);
  if (!reponse.ok) throw new Error(messageErreur(corps, reponse.status));
  return corps;
}

function messageErreur(corps, statut) {
  const detail = corps && corps.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((e) => e.msg).join(" ; ");  // erreurs de validation (422)
  return `Erreur ${statut}`;
}

// Le texte des PDF est inséré dans la page : on l'échappe toujours (pas de HTML injecté),
// y compris les guillemets, car il peut aussi aller dans un attribut (data-titre="...").
function echapper(texte) {
  return (texte == null ? "" : String(texte))
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formaterDate(iso) {
  if (!iso) return "—";
  const [a, m, j] = iso.split("-");
  return `${j}/${m}/${a}`;
}

const STATUTS = {
  termine: ["Indexé", "ok"],
  en_attente: ["En attente", "attente"],
  erreur: ["Erreur", "erreur"],
};

function badgeStatut(statut) {
  const [libelle, classe] = STATUTS[statut] || [statut, "attente"];
  return `<span class="badge ${classe}">${echapper(libelle)}</span>`;
}

function libelleArticle(numero) {
  return numero === "premier" ? "Article premier" : `Art. ${numero}`;
}

function paramUrl(nom) {
  return new URLSearchParams(window.location.search).get(nom);
}

// Affiche un message dans une zone (type : "info", "succes", "erreur"). Texte vide = cacher.
function afficherMessage(zone, texte, type = "info") {
  zone.className = `message ${type}`;
  zone.textContent = texte;
  zone.hidden = !texte;
}
