from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional, List


# ──────────────────────────────────────────────
#  Auth
# ──────────────────────────────────────────────

class InscriptionRequest(BaseModel):
    nom: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    mot_de_passe: str = Field(..., min_length=8, description="Au moins 8 caractères")


class ConnexionRequest(BaseModel):
    email: EmailStr
    mot_de_passe: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UtilisateurResponse(BaseModel):
    id: int
    nom: str
    email: str
    role: str
    date_creation: datetime

    class Config:
        from_attributes = True


class ProfilUpdateRequest(BaseModel):
    nom: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None


class PasswordUpdateRequest(BaseModel):
    ancien_mot_de_passe: str
    nouveau_mot_de_passe: str = Field(..., min_length=8)


# ──────────────────────────────────────────────
#  Conversations
# ──────────────────────────────────────────────

class ConversationCreate(BaseModel):
    titre: str = "Nouvelle conversation"


class ConversationRename(BaseModel):
    titre: str = Field(..., min_length=1, max_length=255)


class ConversationResponse(BaseModel):
    id: int
    titre: str
    date_creation: datetime
    date_maj: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────
#  Messages
# ──────────────────────────────────────────────

class MessageCreate(BaseModel):
    contenu: str = Field(..., min_length=1)


class SourceResponse(BaseModel):
    passage_id: int
    numero_article: Optional[str] = None
    texte: str
    document_titre: Optional[str] = None
    score_similarite: Optional[float] = None
    rang: Optional[int] = None


class MessageResponse(BaseModel):
    id: int
    auteur: str
    contenu: str
    est_refus: bool
    date_envoi: datetime
    sources: List[SourceResponse] = []

    class Config:
        from_attributes = True
