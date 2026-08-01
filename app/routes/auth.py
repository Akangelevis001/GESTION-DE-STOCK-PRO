import re
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user

from app.models import db, Utilisateur, Boutique, JournalActivite
from app import limiter

auth_bp = Blueprint("auth", __name__)


def slugify(nom):
    s = re.sub(r"[^a-z0-9]+", "-", nom.lower()).strip("-")
    return s or "boutique"


def unique_slug(nom):
    base = slugify(nom)
    slug = base
    i = 1
    while Boutique.query.filter_by(slug=slug).first():
        i += 1
        slug = f"{base}-{i}"
    return slug


@auth_bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if request.method == "POST":
        nom_boutique = request.form.get("nom_boutique", "").strip()
        nom_utilisateur = request.form.get("nom_utilisateur", "").strip()
        email = request.form.get("email", "").strip()
        telephone = request.form.get("telephone", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")
        confirmation = request.form.get("confirmation", "")

        erreurs = []
        if len(nom_boutique) < 2:
            erreurs.append("Le nom de la boutique est requis.")
        if len(nom_utilisateur) < 3:
            erreurs.append("Identifiant : 3 caractères minimum.")
        if Utilisateur.query.filter_by(nom_utilisateur=nom_utilisateur).first():
            erreurs.append("Cet identifiant est déjà utilisé.")
        if len(mot_de_passe) < 8:
            erreurs.append("Mot de passe : 8 caractères minimum.")
        if mot_de_passe != confirmation:
            erreurs.append("Les mots de passe ne correspondent pas.")

        if erreurs:
            for e in erreurs:
                flash(e, "danger")
            return render_template("auth/inscription.html")

        boutique = Boutique(
            nom=nom_boutique,
            slug=unique_slug(nom_boutique),
            telephone=telephone,
            email_contact=email,
            fin_essai_gratuit=datetime.utcnow() + timedelta(days=current_app.config["ESSAI_GRATUIT_JOURS"]),
        )
        db.session.add(boutique)
        db.session.flush()

        user = Utilisateur(
            boutique_id=boutique.id,
            nom_utilisateur=nom_utilisateur,
            email=email,
            role="commercant",
        )
        user.set_password(mot_de_passe)
        db.session.add(user)
        db.session.add(JournalActivite(boutique_id=boutique.id, action=f"Inscription boutique '{nom_boutique}'"))
        db.session.commit()

        login_user(user)
        flash(f"Bienvenue ! Votre essai gratuit de {current_app.config['ESSAI_GRATUIT_JOURS']} jours a commencé.", "success")
        return redirect(url_for("shop.dashboard"))

    return render_template("auth/inscription.html")


@auth_bp.route("/connexion", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        nom_utilisateur = request.form.get("nom_utilisateur", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")

        user = Utilisateur.query.filter_by(nom_utilisateur=nom_utilisateur).first()

        if user and user.verrouille_jusqu_a and user.verrouille_jusqu_a > datetime.utcnow():
            minutes = int((user.verrouille_jusqu_a - datetime.utcnow()).total_seconds() // 60) + 1
            flash(f"Compte temporairement verrouillé suite à trop de tentatives. Réessayez dans {minutes} min.", "danger")
            return render_template("auth/login.html")

        if user and user.actif and user.check_password(mot_de_passe):
            user.tentatives_echouees = 0
            user.verrouille_jusqu_a = None
            db.session.add(JournalActivite(
                boutique_id=user.boutique_id, utilisateur_id=user.id,
                action="Connexion réussie", adresse_ip=request.remote_addr
            ))
            db.session.commit()
            login_user(user)
            return redirect(url_for("index"))

        if user:
            user.tentatives_echouees = (user.tentatives_echouees or 0) + 1
            if user.tentatives_echouees >= current_app.config["MAX_LOGIN_ATTEMPTS"]:
                user.verrouille_jusqu_a = datetime.utcnow() + timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
                user.tentatives_echouees = 0
            db.session.commit()

        flash("Identifiant ou mot de passe incorrect.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/deconnexion")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
