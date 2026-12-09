/* ══════════════════════════════════════════════
   chat.js — Conversations & Messages management
   ══════════════════════════════════════════════ */

// Require authentication
requireAuth();

let currentConvId = null;

// ──────────────────────────────────────────────
//  DOM elements
// ──────────────────────────────────────────────

const conversationListEl = document.getElementById("conversation-list");
const chatMessagesEl = document.getElementById("chat-messages");
const emptyStateEl = document.getElementById("empty-state");
const chatInputArea = document.getElementById("chat-input-area");
const messageForm = document.getElementById("message-form");
const messageInput = document.getElementById("message-input");
const currentConvTitleEl = document.getElementById("current-conv-title");
const searchConvInput = document.getElementById("search-conv");

// Buttons
const btnNewConv = document.getElementById("btn-new-conv");
const btnLogout = document.getElementById("btn-logout");
const btnProfil = document.getElementById("btn-profil");
const btnToggleSidebar = document.getElementById("btn-toggle-sidebar");
const sidebar = document.getElementById("sidebar");

// Modals
const modalProfil = document.getElementById("modal-profil");
const profilForm = document.getElementById("profil-form");
const btnCloseProfil = document.getElementById("btn-close-profil");

const modalRename = document.getElementById("modal-rename");
const renameForm = document.getElementById("rename-form");
const renameInput = document.getElementById("rename-input");
const btnCloseRename = document.getElementById("btn-close-rename");

let renameTargetId = null;
let allConversations = [];

// ──────────────────────────────────────────────
//  Conversations
// ──────────────────────────────────────────────

async function loadConversations() {
    const res = await fetch("/api/conversations/", {
        headers: { ...authHeaders() },
    });

    if (res.status === 401) { logout(); return; }
    allConversations = await res.json();
    renderConversations(allConversations);
}

function renderConversations(conversations) {
    conversationListEl.innerHTML = "";

    conversations.forEach((conv) => {
        const li = document.createElement("li");
        li.className = conv.id === currentConvId ? "active" : "";

        li.innerHTML = `
            <span class="conv-title">${escapeHtml(conv.titre)}</span>
            <span class="conv-actions">
                <button title="Renommer" onclick="openRenameModal(event, ${conv.id}, '${escapeHtml(conv.titre)}')">✏️</button>
                <button title="Supprimer" onclick="deleteConversation(event, ${conv.id})">🗑️</button>
            </span>
        `;

        li.addEventListener("click", () => selectConversation(conv.id, conv.titre));
        conversationListEl.appendChild(li);
    });
}

async function createConversation() {
    const res = await fetch("/api/conversations/", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ titre: "Nouvelle conversation" }),
    });

    if (res.status === 401) { logout(); return; }
    const conv = await res.json();
    await loadConversations();
    selectConversation(conv.id, conv.titre);
}

async function selectConversation(convId, titre) {
    currentConvId = convId;
    currentConvTitleEl.textContent = titre;
    chatInputArea.style.display = "block";
    emptyStateEl.style.display = "none";

    // Update active state in sidebar
    document.querySelectorAll(".conversation-list li").forEach((li, idx) => {
        li.className = allConversations[idx]?.id === convId ? "active" : "";
    });

    // Close sidebar on mobile
    sidebar.classList.remove("open");

    await loadMessages(convId);
}

async function deleteConversation(event, convId) {
    event.stopPropagation();
    if (!confirm("Supprimer cette conversation et tous ses messages ?")) return;

    await fetch(`/api/conversations/${convId}`, {
        method: "DELETE",
        headers: { ...authHeaders() },
    });

    if (currentConvId === convId) {
        currentConvId = null;
        currentConvTitleEl.textContent = "Sélectionnez une conversation";
        chatMessagesEl.innerHTML = "";
        emptyStateEl.style.display = "block";
        chatInputArea.style.display = "none";
    }

    await loadConversations();
}

// ──────────────────────────────────────────────
//  Messages
// ──────────────────────────────────────────────

async function loadMessages(convId) {
    const res = await fetch(`/api/conversations/${convId}/messages`, {
        headers: { ...authHeaders() },
    });

    if (res.status === 401) { logout(); return; }
    const messages = await res.json();
    // Ignore a slower response if the user has selected another conversation.
    if (currentConvId !== convId) return;

    chatMessagesEl.innerHTML = "";

    if (messages.length === 0) {
        chatMessagesEl.innerHTML = `
            <div class="empty-state">
                <p>Posez votre première question !</p>
            </div>
        `;
        return;
    }

    messages.forEach((msg) => renderMessage(msg));
    scrollToBottom();
}

function renderMessage(msg) {
    const div = document.createElement("div");
    div.className = `message ${msg.auteur}`;

    let html = "";

    if (msg.est_refus) {
        html += `<span class="refus-badge">Hors corpus</span>`;
    }

    html += `<p>${escapeHtml(msg.contenu)}</p>`;

    // Afficher les sources si c'est une réponse de l'assistant
    if (msg.sources && msg.sources.length > 0) {
        html += `<div class="sources"><strong>📄 Sources :</strong>`;
        msg.sources.forEach((src) => {
            html += `
                <div class="source-item">
                    <strong>${escapeHtml(src.document_titre || "Document")}</strong>
                    ${src.numero_article ? ` — Art. ${escapeHtml(src.numero_article)}` : ""}
                    <br>
                    <small>${escapeHtml(src.texte.substring(0, 150))}${src.texte.length > 150 ? "..." : ""}</small>
                    ${src.score_similarite ? `<br><small>Score : ${src.score_similarite.toFixed(3)}</small>` : ""}
                </div>
            `;
        });
        html += `</div>`;
    }

    div.innerHTML = html;
    chatMessagesEl.appendChild(div);
}

function showLoadingIndicator() {
    const div = document.createElement("div");
    div.className = "loading-indicator";
    div.id = "loading-indicator";
    div.innerHTML = `Haqqek réfléchit <span class="dots"><span>.</span><span>.</span><span>.</span></span>`;
    chatMessagesEl.appendChild(div);
    scrollToBottom();
}

function removeLoadingIndicator() {
    const el = document.getElementById("loading-indicator");
    if (el) el.remove();
}

async function sendMessage(contenu) {
    if (!currentConvId) return;
    const conversationId = currentConvId;

    // Afficher le message de l'utilisateur immédiatement
    renderMessage({ auteur: "utilisateur", contenu, est_refus: false, sources: [] });
    scrollToBottom();
    messageInput.value = "";
    messageInput.disabled = true;
    showLoadingIndicator();
    try {
        const res = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json", ...authHeaders() },
            body: JSON.stringify({ conversation_id: conversationId, contenu }),
        });
        if (res.status === 401) { logout(); return; }
        if (!res.ok) {
            const error = await res.json().catch(() => ({}));
            throw new Error(error.detail || "Impossible d'obtenir une réponse.");
        }
        const answer = await res.json();
        removeLoadingIndicator();
        if (currentConvId === conversationId) {
            renderMessage(answer);
            scrollToBottom();
        }
        await loadConversations();
    } catch (error) {
        removeLoadingIndicator();
        if (currentConvId === conversationId) {
            renderMessage({ auteur: "assistant", contenu: error.message, est_refus: true, sources: [] });
            scrollToBottom();
        }
    } finally {
        messageInput.disabled = false;
        messageInput.focus();
    }
}

// ──────────────────────────────────────────────
//  Rename modal
// ──────────────────────────────────────────────

function openRenameModal(event, convId, currentTitle) {
    event.stopPropagation();
    renameTargetId = convId;
    renameInput.value = currentTitle;
    modalRename.style.display = "flex";
    renameInput.focus();
}

renameForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!renameTargetId) return;

    const targetId = renameTargetId;
    const newTitle = renameInput.value.trim();
    await fetch(`/api/conversations/${targetId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ titre: newTitle }),
    });

    modalRename.style.display = "none";
    renameTargetId = null;

    if (targetId === currentConvId) {
        currentConvTitleEl.textContent = newTitle;
    }

    await loadConversations();
});

btnCloseRename.addEventListener("click", () => {
    modalRename.style.display = "none";
});

// ──────────────────────────────────────────────
//  Profil modal
// ──────────────────────────────────────────────

btnProfil.addEventListener("click", async () => {
    const profil = await fetchProfil();
    if (!profil) return;
    document.getElementById("profil-nom").value = profil.nom;
    document.getElementById("profil-email").value = profil.email;
    modalProfil.style.display = "flex";
});

profilForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("profil-error");
    errorEl.style.display = "none";

    try {
        await updateProfil(
            document.getElementById("profil-nom").value.trim(),
            document.getElementById("profil-email").value.trim()
        );
        modalProfil.style.display = "none";
    } catch (err) {
        errorEl.textContent = err.message;
        errorEl.style.display = "block";
    }
});

btnCloseProfil.addEventListener("click", () => {
    modalProfil.style.display = "none";
});

// ──────────────────────────────────────────────
//  Search conversations
// ──────────────────────────────────────────────

searchConvInput.addEventListener("input", (e) => {
    const query = e.target.value.toLowerCase();
    const filtered = allConversations.filter((c) =>
        c.titre.toLowerCase().includes(query)
    );
    renderConversations(filtered);
});

// ──────────────────────────────────────────────
//  Event listeners
// ──────────────────────────────────────────────

btnNewConv.addEventListener("click", createConversation);
btnLogout.addEventListener("click", logout);

btnToggleSidebar.addEventListener("click", () => {
    sidebar.classList.toggle("open");
});

messageForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const contenu = messageInput.value.trim();
    if (contenu) sendMessage(contenu);
});

// ──────────────────────────────────────────────
//  Utility
// ──────────────────────────────────────────────

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function scrollToBottom() {
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
}

// ──────────────────────────────────────────────
//  Init
// ──────────────────────────────────────────────

loadConversations();
