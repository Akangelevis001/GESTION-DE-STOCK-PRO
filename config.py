import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    # --- Sécurité ---
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key-in-production-2026")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    WTF_CSRF_ENABLED = True

    # --- Base de données ---
    # En production, définir DATABASE_URL (PostgreSQL, ex: postgres://user:pass@host/db)
    # En local, utilise SQLite automatiquement.
    _db_url = os.environ.get("DATABASE_URL", "")
    if _db_url.startswith("postgres://"):
        _db_url = _db_url.replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_DATABASE_URI = _db_url or f"sqlite:///{os.path.join(basedir, 'saas.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- Règles métier ---
    ESSAI_GRATUIT_JOURS = 7
    CYCLE_ABONNEMENT_JOURS = 30
    PALIERS_ABONNEMENT = {
        "standard": {"nom": "Standard", "prix": 10000, "max_transactions_mois": 200, "avantages": [
            "Facturation & devis illimités",
            "Gestion de stock",
            "Jusqu'à 200 ventes/mois",
            "Rapports hebdomadaires"
        ]},
        "pro": {"nom": "Pro", "prix": 15000, "max_transactions_mois": 800, "avantages": [
            "Tout Standard",
            "Jusqu'à 800 ventes/mois",
            "Rapports quotidiens SMS/WhatsApp",
            "Inventaire sélectif avancé",
            "Support prioritaire"
        ]},
        "premium": {"nom": "Premium", "prix": 20000, "max_transactions_mois": None, "avantages": [
            "Tout Pro",
            "Ventes illimitées",
            "Intégration FNE incluse",
            "Multi-utilisateurs (caissiers)",
            "Support dédié"
        ]},
    }

    # --- FNE (DGI Côte d'Ivoire) ---
    # Chaque boutique fournit ses propres identifiants API dans ses paramètres.
    FNE_API_BASE_URL = os.environ.get("FNE_API_BASE_URL", "https://api.dgi.gouv.ci/fne")  # placeholder, à confirmer avec doc officielle DGI

    # --- Rate limiting login ---
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_LOCKOUT_MINUTES = 15
