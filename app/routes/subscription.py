from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user

from app.models import db, JournalActivite

subscription_bp = Blueprint("subscription", __name__)


@subscription_bp.route("/verrouille")
@login_required
def verrouille():
    if current_user.is_super_admin():
        return redirect(url_for("admin.dashboard"))
    boutique = current_user.boutique
    paliers = current_app.config["PALIERS_ABONNEMENT"]
    return render_template("shop/verrouille.html", boutique=boutique, paliers=paliers)


@subscription_bp.route("/choisir/<palier>", methods=["POST"])
@login_required
def choisir_palier(palier):
    if current_user.is_super_admin():
        return redirect(url_for("admin.dashboard"))
    paliers = current_app.config["PALIERS_ABONNEMENT"]
    if palier not in paliers:
        flash("Palier invalide.", "danger")
        return redirect(url_for("subscription.verrouille"))

    boutique = current_user.boutique
    boutique.palier_abonnement = palier
    db.session.add(JournalActivite(
        boutique_id=boutique.id, utilisateur_id=current_user.id,
        action=f"Demande d'abonnement palier '{palier}' — en attente de validation admin"
    ))
    db.session.commit()
    flash(
        f"Palier {paliers[palier]['nom']} sélectionné ({paliers[palier]['prix']:,} FCFA/mois). "
        "Effectuez le paiement puis contactez l'administrateur pour l'activation de votre compte.".replace(",", " "),
        "info"
    )
    return redirect(url_for("subscription.verrouille"))
