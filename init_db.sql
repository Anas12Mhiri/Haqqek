-- ══════════════════════════════════════════════
-- Haqqek — Script d'initialisation de la base de données
-- À exécuter dans MySQL avant de lancer l'application
-- ══════════════════════════════════════════════

CREATE DATABASE IF NOT EXISTS haqqek
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE haqqek;

-- Note : les tables sont créées automatiquement par SQLAlchemy
-- via Base.metadata.create_all() dans app/main.py.
-- Ce script est fourni uniquement pour créer la base de données.
