from flask import Blueprint, render_template, send_file, request
from flask_login import login_required, current_user

from app.models import Vente
from app.utils.decorators import commercant_or_caissier_required
from app.utils.pdf import generer_pdf_vente

invoices_bp = Blueprint("invoices", __name__)


@invoices_bp.route("/")
@login_required
@commercant_or_caissier_required
def liste():
    bid = current_user.boutique_id
    type_document = request.args.get("type", "")
    query = Vente.query.filter_by(boutique_id=bid)
    if type_document:
        query = query.filter_by(type_document=type_document)
    ventes = query.order_by(Vente.date_vente.desc()).limit(200).all()
    return render_template("invoices/liste.html", ventes=ventes, type_document=type_document)


@invoices_bp.route("/<int:vente_id>")
@login_required
@commercant_or_caissier_required
def detail(vente_id):
    bid = current_user.boutique_id
    vente = Vente.query.filter_by(id=vente_id, boutique_id=bid).first_or_404()
    return render_template("invoices/detail.html", vente=vente, boutique=current_user.boutique)


@invoices_bp.route("/<int:vente_id>/imprimer")
@login_required
@commercant_or_caissier_required
def imprimer(vente_id):
    bid = current_user.boutique_id
    vente = Vente.query.filter_by(id=vente_id, boutique_id=bid).first_or_404()
    if vente.type_document == "recu_caisse":
        return render_template("invoices/impression_thermique.html", vente=vente, boutique=current_user.boutique)
    return render_template("invoices/impression.html", vente=vente, boutique=current_user.boutique)


@invoices_bp.route("/<int:vente_id>/pdf")
@login_required
@commercant_or_caissier_required
def pdf(vente_id):
    bid = current_user.boutique_id
    vente = Vente.query.filter_by(id=vente_id, boutique_id=bid).first_or_404()
    buffer = generer_pdf_vente(current_user.boutique, vente)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True,
                      download_name=f"{vente.numero_document}.pdf")
