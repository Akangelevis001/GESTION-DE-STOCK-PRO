from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app.models import db, Client
from app.utils.decorators import commercant_or_caissier_required

clients_bp = Blueprint("clients", __name__)


@clients_bp.route("/")
@login_required
@commercant_or_caissier_required
def liste():
    bid = current_user.boutique_id
    clients = Client.query.filter_by(boutique_id=bid).order_by(Client.nom).all()
    return render_template("clients/liste.html", clients=clients)


@clients_bp.route("/nouveau", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def nouveau():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        if not nom:
            flash("Le nom du client est requis.", "danger")
            return render_template("clients/form.html")
        client = Client(
            boutique_id=current_user.boutique_id, nom=nom,
            telephone=request.form.get("telephone", "").strip(),
            adresse=request.form.get("adresse", "").strip(),
            email=request.form.get("email", "").strip(),
        )
        db.session.add(client)
        db.session.commit()
        flash(f"Client '{nom}' ajouté.", "success")
        return redirect(url_for("clients.liste"))
    return render_template("clients/form.html")


@clients_bp.route("/<int:client_id>/supprimer", methods=["POST"])
@login_required
@commercant_or_caissier_required
def supprimer(client_id):
    bid = current_user.boutique_id
    client = Client.query.filter_by(id=client_id, boutique_id=bid).first_or_404()
    db.session.delete(client)
    db.session.commit()
    flash("Client supprimé.", "info")
    return redirect(url_for("clients.liste"))
