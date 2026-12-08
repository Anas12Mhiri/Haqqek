from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Enum, Float
)
from sqlalchemy.orm import relationship
from datetime import datetime
from backend.app.database import Base


class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    mot_de_passe_hash = Column(String(255), nullable=False)
    role = Column(Enum("utilisateur", "admin"), default="utilisateur", nullable=False)
    est_actif = Column(Boolean, default=True)
    date_creation = Column(DateTime, default=datetime.utcnow)

    conversations = relationship(
        "Conversation", back_populates="utilisateur", cascade="all, delete-orphan"
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    utilisateur_id = Column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    titre = Column(String(255), default="Nouvelle conversation")
    date_creation = Column(DateTime, default=datetime.utcnow)
    date_maj = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    utilisateur = relationship("Utilisateur", back_populates="conversations")
    messages = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan",
        order_by="Message.date_envoi"
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        Integer,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    auteur = Column(Enum("utilisateur", "assistant"), nullable=False)
    contenu = Column(Text, nullable=False)
    est_refus = Column(Boolean, default=False)
    date_envoi = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")
    sources = relationship(
        "SourceMessage", back_populates="message", cascade="all, delete-orphan"
    )


class Document(Base):
    """Juridical document imported by an admin (Anas's part — kept here for FK integrity)."""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    ajoute_par = Column(Integer, ForeignKey("utilisateurs.id"), nullable=True)
    titre = Column(String(255), nullable=False)
    type = Column(Enum("loi", "code", "decret", "texte_reglementaire"), nullable=True)
    numero = Column(String(100), nullable=True)
    date_publication = Column(DateTime, nullable=True)
    source = Column(String(255), nullable=True)
    chemin_fichier = Column(String(500), nullable=True)
    statut_indexation = Column(
        Enum("en_attente", "en_cours", "termine", "erreur"),
        default="en_attente",
    )

    passages = relationship("Passage", back_populates="document", cascade="all, delete-orphan")


class Passage(Base):
    """Extracted article/passage from a document, indexed in ChromaDB."""
    __tablename__ = "passages"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    numero_article = Column(String(50), nullable=True)
    page = Column(Integer, nullable=True)
    texte = Column(Text, nullable=False)

    document = relationship("Document", back_populates="passages")
    source_messages = relationship("SourceMessage", back_populates="passage")


class SourceMessage(Base):
    """Join table: links an assistant message to the passages it cited."""
    __tablename__ = "source_messages"

    message_id = Column(
        Integer,
        ForeignKey("messages.id", ondelete="CASCADE"),
        primary_key=True,
    )
    passage_id = Column(
        Integer,
        ForeignKey("passages.id", ondelete="CASCADE"),
        primary_key=True,
    )
    score_similarite = Column(Float, nullable=True)
    rang = Column(Integer, nullable=True)

    message = relationship("Message", back_populates="sources")
    passage = relationship("Passage", back_populates="source_messages")
