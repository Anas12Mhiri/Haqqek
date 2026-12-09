import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.database import engine, Base
from backend.app.routes import conversations
from backend.app.routes import auth
from backend.app.routes import documents  # F01 + F02 (Ouissal)
from backend.app.routes import chat  # F03 + F04 (Omar) : liaison


# Créer toutes les tables dans MySQL
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Haqqek API",
    description="API du chatbot juridique tunisien",
    version="1.0.0",
)

# CORS — pour permettre au frontend de communiquer avec l'API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # À restreindre en production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(documents.router)  # F01 + F02 (Ouissal)
app.include_router(chat.router)  # F03 + F04 (Omar)

# Servir le frontend (fichiers statiques)
# Chemin absolu : fonctionne depuis la racine comme depuis backend/ (pytest)
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
