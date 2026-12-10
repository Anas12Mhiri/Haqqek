/* ══════════════════════════════════════════════
   auth.js — Inscription, Connexion, Token management
   ══════════════════════════════════════════════ */

const API_BASE = "";  // Same origin

/**
 * Store and retrieve the JWT token from localStorage.
 */
function getToken() {
    return localStorage.getItem("haqqek_token");
}

function setToken(token) {
    localStorage.setItem("haqqek_token", token);
}

function removeToken() {
    localStorage.removeItem("haqqek_token");
}

/**
 * Returns the Authorization header for authenticated requests.
 */
function authHeaders() {
    const token = getToken();
    if (!token) return {};
    return { Authorization: `Bearer ${token}` };
}

/**
 * Check if the user is logged in. If not, redirect to connexion page.
 */
function requireAuth() {
    if (!getToken()) {
        window.location.href = "/connexion.html";
    }
}

/**
 * If the user is already logged in, redirect to chat.
 */
async function redirectIfLoggedIn() {
    if (getToken()) {
    // Administrateur -> page Documents (F01) ; utilisateur -> chat
    const profil = await fetchProfil().catch(() => null);
    window.location.href = profil && profil.role === "admin" ? "/documents.html" : "/chat.html";
    }
}

/**
 * Register a new user.
 */
async function register(nom, email, mot_de_passe) {
    const res = await fetch(`${API_BASE}/api/auth/inscription`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nom, email, mot_de_passe }),
    });

    if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Erreur lors de l'inscription");
    }

    // Inscription réussie → rediriger vers la connexion
    window.location.href = "/connexion.html";
}

/**
 * Log in and store the JWT token.
 */
async function login(email, mot_de_passe) {
    const res = await fetch(`${API_BASE}/api/auth/connexion`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, mot_de_passe }),
    });

    if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Email ou mot de passe incorrect");
    }

    const data = await res.json();
    setToken(data.access_token);
    window.location.href = "/chat.html";
}

/**
 * Log out: remove token and redirect.
 */
function logout() {
    removeToken();
    window.location.href = "/connexion.html";
}

/**
 * Fetch the current user's profile.
 */
async function fetchProfil() {
    const res = await fetch(`${API_BASE}/api/auth/profil`, {
        headers: { ...authHeaders() },
    });

    if (res.status === 401) {
        logout();
        return null;
    }

    if (!res.ok) throw new Error("Erreur lors du chargement du profil");
    return await res.json();
}

/**
 * Update the current user's profile.
 */
async function updateProfil(nom, email) {
    const body = {};
    if (nom) body.nom = nom;
    if (email) body.email = email;

    const res = await fetch(`${API_BASE}/api/auth/profil`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify(body),
    });

    if (res.status === 401) { logout(); return null; }
    if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Erreur lors de la mise à jour");
    }
    return await res.json();
}
