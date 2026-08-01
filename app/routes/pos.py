from flask import Blueprint, render_template
from flask_login import login_required, current_user

from app.models import Produit, Client
from app.utils.decorators import commercant_or_caissier_required

pos_bp = Blueprint("pos", __name__)


@pos_bp.route("/")
@login_required
@commercant_or_caissier_required
def caisse():
    bid = current_user.boutique_id
    produits = Produit.query.filter_by(boutique_id=bid, actif=True).order_by(Produit.nom).all()
    clients = Client.query.filter_by(boutique_id=bid).order_by(Client.nom).all()
    return render_template("pos/caisse.html", produits=produits, clients=clients, boutique=current_user.boutique)
