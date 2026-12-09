from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Utilisateur
from backend.app.schemas import (
    InscriptionRequest,
    ConnexionRequest,
    TokenResponse,
    UtilisateurResponse,
    ProfilUpdateRequest,
    PasswordUpdateRequest,
)
from backend.app.auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentification"])


# ──────────────────────────────────────────────
#  Inscription
# ──────────────────────────────────────────────

@router.post("/inscription", response_model=UtilisateurResponse, status_code=201)
def inscription(data: InscriptionRequest, db: Session = Depends(get_db)):
    """Créer un nouveau compte utilisateur."""
    existing = db.query(Utilisateur).filter(Utilisateur.email == data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cet email est déjà utilisé",
        )

    user = Utilisateur(
        nom=data.nom,
        email=data.email,
        mot_de_passe_hash=hash_password(data.mot_de_passe),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ──────────────────────────────────────────────
#  Connexion
# ──────────────────────────────────────────────

@router.post("/connexion", response_model=TokenResponse)
def connexion(data: ConnexionRequest, db: Session = Depends(get_db)):
    """Authentifier un utilisateur et retourner un token JWT."""
    user = db.query(Utilisateur).filter(Utilisateur.email == data.email).first()
    if not user or not verify_password(data.mot_de_passe, user.mot_de_passe_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
        )
    if not user.est_actif:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Compte désactivé",
        )
    return TokenResponse(access_token=create_access_token(user.id))


@router.post("/token", response_model=TokenResponse, include_in_schema=False)
def connexion_swagger(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Connexion par formulaire pour le bouton « Authorize » de Swagger (username = email)."""
    return connexion(ConnexionRequest(email=form.username, mot_de_passe=form.password), db)


# ──────────────────────────────────────────────
#  Profil
# ──────────────────────────────────────────────

@router.get("/profil", response_model=UtilisateurResponse)
def get_profil(current_user: Utilisateur = Depends(get_current_user)):
    """Consulter le profil de l'utilisateur connecté."""
    return current_user


@router.put("/profil", response_model=UtilisateurResponse)
def update_profil(
    data: ProfilUpdateRequest,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Modifier le nom ou l'email de l'utilisateur connecté."""
    if data.nom is not None:
        current_user.nom = data.nom
    if data.email is not None:
        # Vérifier que le nouvel email n'est pas déjà pris
        existing = (
            db.query(Utilisateur)
            .filter(Utilisateur.email == data.email, Utilisateur.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(400, "Cet email est déjà utilisé")
        current_user.email = data.email
    db.commit()
    db.refresh(current_user)
    return current_user


@router.put("/profil/mot-de-passe")
def update_password(
    data: PasswordUpdateRequest,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Modifier le mot de passe de l'utilisateur connecté."""
    if not verify_password(data.ancien_mot_de_passe, current_user.mot_de_passe_hash):
        raise HTTPException(400, "Ancien mot de passe incorrect")
    current_user.mot_de_passe_hash = hash_password(data.nouveau_mot_de_passe)
    db.commit()
    return {"detail": "Mot de passe modifié avec succès"}
