from flask import Flask, redirect, url_for, session
from flask_login import LoginManager, current_user
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import Config
from app.models import db, Utilisateur

login_manager = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["300 per hour"])


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Veuillez vous connecter pour accéder à cette page."
    csrf.init_app(app)
    limiter.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return Utilisateur.query.get(int(user_id))

    # --- En-têtes de sécurité HTTP sur toutes les réponses ---
    @app.after_request
    def set_secure_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:;"
        )
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    # --- Blueprints ---
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.shop import shop_bp
    from app.routes.pos import pos_bp
    from app.routes.stock import stock_bp
    from app.routes.invoices import invoices_bp
    from app.routes.settings import settings_bp
    from app.routes.api import api_bp
    from app.routes.subscription import subscription_bp
    from app.routes.clients import clients_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(shop_bp)
    app.register_blueprint(pos_bp, url_prefix="/caisse")
    app.register_blueprint(stock_bp, url_prefix="/stock")
    app.register_blueprint(invoices_bp, url_prefix="/factures")
    app.register_blueprint(settings_bp, url_prefix="/parametres")
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(subscription_bp, url_prefix="/abonnement")
    app.register_blueprint(clients_bp, url_prefix="/clients")

    csrf.exempt(api_bp)  # API JSON interne au SPA POS, protégée par session + login_required

    @app.route("/manifest.json")
    def manifest():
        return app.send_static_file("manifest.json")

    @app.route("/service-worker.js")
    def sw():
        resp = app.send_static_file("js/service-worker.js")
        resp.headers["Service-Worker-Allowed"] = "/"
        return resp

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.is_super_admin():
                return redirect(url_for("admin.dashboard"))
            return redirect(url_for("shop.dashboard"))
        return redirect(url_for("auth.login"))

    with app.app_context():
        db.create_all()
        from app.utils.seed import seed_super_admin
        seed_super_admin()

    return app
