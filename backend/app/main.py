from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.database import engine, Base
from backend.app.routes import conversations
from backend.app.routes import auth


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

# Servir le frontend (fichiers statiques)
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
