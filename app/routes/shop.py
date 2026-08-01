from datetime import datetime, timedelta
from flask import Blueprint, render_template
from flask_login import login_required, current_user

from app.models import Produit, Vente
from app.utils.decorators import commercant_or_caissier_required

shop_bp = Blueprint("shop", __name__)


@shop_bp.route("/tableau-de-bord")
@login_required
@commercant_or_caissier_required
def dashboard():
    boutique = current_user.boutique
    bid = boutique.id

    debut_jour = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    ventes_jour = Vente.query.filter(Vente.boutique_id == bid, Vente.date_vente >= debut_jour).all()
    ca_jour = sum(v.montant_ttc for v in ventes_jour)

    debut_mois = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    ventes_mois = Vente.query.filter(Vente.boutique_id == bid, Vente.date_vente >= debut_mois).all()
    ca_mois = sum(v.montant_ttc for v in ventes_mois)

    produits = Produit.query.filter_by(boutique_id=bid, actif=True).all()
    ruptures = [p for p in produits if p.en_rupture()]
    alertes = [p for p in produits if p.en_alerte()]

    dernieres_ventes = Vente.query.filter_by(boutique_id=bid).order_by(Vente.date_vente.desc()).limit(8).all()

    return render_template(
        "shop/dashboard.html", boutique=boutique,
        ca_jour=ca_jour, nb_ventes_jour=len(ventes_jour),
        ca_mois=ca_mois, nb_ventes_mois=len(ventes_mois),
        ruptures=ruptures, alertes=alertes, dernieres_ventes=dernieres_ventes,
        nb_produits=len(produits),
    )
