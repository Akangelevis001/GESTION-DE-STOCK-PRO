from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user

from app.models import db, Produit, CategorieProduit, MouvementStock, InventaireSelectif, LigneInventaire, JournalActivite
from app.utils.decorators import commercant_or_caissier_required

stock_bp = Blueprint("stock", __name__)


@stock_bp.route("/")
@login_required
@commercant_or_caissier_required
def liste():
    bid = current_user.boutique_id
    q = request.args.get("q", "").strip()
    query = Produit.query.filter_by(boutique_id=bid, actif=True)
    if q:
        query = query.filter(Produit.nom.ilike(f"%{q}%"))
    produits = query.order_by(Produit.nom).all()
    categories = CategorieProduit.query.filter_by(boutique_id=bid).all()
    return render_template("stock/liste.html", produits=produits, categories=categories, q=q)


@stock_bp.route("/nouveau", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def nouveau():
    bid = current_user.boutique_id
    categories = CategorieProduit.query.filter_by(boutique_id=bid).all()

    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        if not nom:
            flash("Le nom du produit est requis.", "danger")
            return render_template("stock/form.html", categories=categories, produit=None)

        try:
            prix_achat = float(request.form.get("prix_achat") or 0)
            prix_vente = float(request.form.get("prix_vente") or 0)
            quantite_stock = float(request.form.get("quantite_stock") or 0)
            seuil_alerte = float(request.form.get("seuil_alerte") or 5)
        except ValueError:
            flash("Valeurs numériques invalides.", "danger")
            return render_template("stock/form.html", categories=categories, produit=None)

        reference = request.form.get("reference", "").strip()
        if reference and Produit.query.filter_by(boutique_id=bid, reference=reference, actif=True).first():
            flash(f"La référence '{reference}' est déjà utilisée par un autre produit.", "danger")
            return render_template("stock/form.html", categories=categories, produit=None)

        categorie_id = request.form.get("categorie_id") or None

        produit = Produit(
            boutique_id=bid, nom=nom,
            reference=reference,
            categorie_id=categorie_id,
            prix_achat=prix_achat, prix_vente=prix_vente,
            quantite_stock=quantite_stock, seuil_alerte=seuil_alerte,
            unite=request.form.get("unite", "pièce").strip() or "pièce",
        )
        db.session.add(produit)
        db.session.flush()

        db.session.add(MouvementStock(
            boutique_id=bid, produit_id=produit.id, type_mouvement="initial",
            quantite=quantite_stock, quantite_avant=0, quantite_apres=quantite_stock,
            utilisateur_id=current_user.id, note="Stock initial à la création"
        ))
        db.session.commit()
        flash(f"Produit '{nom}' ajouté.", "success")
        return redirect(url_for("stock.liste"))

    return render_template("stock/form.html", categories=categories, produit=None)


@stock_bp.route("/<int:produit_id>/modifier", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def modifier(produit_id):
    bid = current_user.boutique_id
    produit = Produit.query.filter_by(id=produit_id, boutique_id=bid).first_or_404()
    categories = CategorieProduit.query.filter_by(boutique_id=bid).all()

    if request.method == "POST":
        produit.nom = request.form.get("nom", produit.nom).strip()
        reference = request.form.get("reference", "").strip()
        if reference and Produit.query.filter(
            Produit.boutique_id == bid, Produit.reference == reference,
            Produit.actif == True, Produit.id != produit.id
        ).first():
            flash(f"La référence '{reference}' est déjà utilisée par un autre produit.", "danger")
            return render_template("stock/form.html", categories=categories, produit=produit)
        produit.reference = reference
        produit.categorie_id = request.form.get("categorie_id") or None
        produit.prix_achat = float(request.form.get("prix_achat") or 0)
        produit.prix_vente = float(request.form.get("prix_vente") or 0)
        produit.seuil_alerte = float(request.form.get("seuil_alerte") or 5)
        produit.unite = request.form.get("unite", produit.unite).strip()
        db.session.commit()
        flash("Produit mis à jour.", "success")
        return redirect(url_for("stock.liste"))

    return render_template("stock/form.html", categories=categories, produit=produit)


@stock_bp.route("/<int:produit_id>/supprimer", methods=["POST"])
@login_required
@commercant_or_caissier_required
def supprimer(produit_id):
    bid = current_user.boutique_id
    produit = Produit.query.filter_by(id=produit_id, boutique_id=bid).first_or_404()
    produit.actif = False
    db.session.commit()
    flash("Produit supprimé.", "info")
    return redirect(url_for("stock.liste"))


@stock_bp.route("/<int:produit_id>/reapprovisionner", methods=["POST"])
@login_required
@commercant_or_caissier_required
def reapprovisionner(produit_id):
    bid = current_user.boutique_id
    produit = Produit.query.filter_by(id=produit_id, boutique_id=bid).first_or_404()
    try:
        quantite = float(request.form.get("quantite") or 0)
    except ValueError:
        quantite = 0
    if quantite <= 0:
        flash("Quantité invalide.", "danger")
        return redirect(url_for("stock.liste"))

    avant = produit.quantite_stock
    produit.quantite_stock += quantite
    db.session.add(MouvementStock(
        boutique_id=bid, produit_id=produit.id, type_mouvement="reappro",
        quantite=quantite, quantite_avant=avant, quantite_apres=produit.quantite_stock,
        utilisateur_id=current_user.id, note=request.form.get("note", "")
    ))
    db.session.commit()
    flash(f"Stock de '{produit.nom}' mis à jour (+{quantite:g}).", "success")
    return redirect(url_for("stock.liste"))


@stock_bp.route("/mouvements")
@login_required
@commercant_or_caissier_required
def mouvements():
    bid = current_user.boutique_id
    mvts = MouvementStock.query.filter_by(boutique_id=bid).order_by(MouvementStock.date_mouvement.desc()).limit(200).all()
    return render_template("stock/mouvements.html", mouvements=mvts)


# --- Inventaire sélectif ---

@stock_bp.route("/inventaire")
@login_required
@commercant_or_caissier_required
def inventaire_liste():
    bid = current_user.boutique_id
    inventaires = InventaireSelectif.query.filter_by(boutique_id=bid).order_by(InventaireSelectif.date_inventaire.desc()).all()
    return render_template("stock/inventaire_liste.html", inventaires=inventaires)


@stock_bp.route("/inventaire/nouveau", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def inventaire_nouveau():
    bid = current_user.boutique_id
    produits = Produit.query.filter_by(boutique_id=bid, actif=True).order_by(Produit.nom).all()

    if request.method == "POST":
        ids_selectionnes = request.form.getlist("produit_id")
        if not ids_selectionnes:
            flash("Sélectionnez au moins un produit à inventorier.", "danger")
            return render_template("stock/inventaire_form.html", produits=produits)

        ref = f"INV-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        inv = InventaireSelectif(boutique_id=bid, reference=ref, utilisateur_id=current_user.id)
        db.session.add(inv)
        db.session.flush()

        for pid in ids_selectionnes:
            produit = Produit.query.filter_by(id=pid, boutique_id=bid).first()
            if not produit:
                continue
            db.session.add(LigneInventaire(
                inventaire_id=inv.id, produit_id=produit.id,
                quantite_theorique=produit.quantite_stock, quantite_comptee=None, ecart=None
            ))
        db.session.commit()
        return redirect(url_for("stock.inventaire_saisie", inventaire_id=inv.id))

    return render_template("stock/inventaire_form.html", produits=produits)


@stock_bp.route("/inventaire/<int:inventaire_id>/saisie", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def inventaire_saisie(inventaire_id):
    bid = current_user.boutique_id
    inv = InventaireSelectif.query.filter_by(id=inventaire_id, boutique_id=bid).first_or_404()

    if request.method == "POST":
        for ligne in inv.lignes:
            valeur = request.form.get(f"compte_{ligne.id}")
            if valeur is not None and valeur != "":
                ligne.quantite_comptee = float(valeur)
                ligne.ecart = ligne.quantite_comptee - ligne.quantite_theorique
        db.session.commit()
        flash("Comptage enregistré.", "success")
        return redirect(url_for("stock.inventaire_saisie", inventaire_id=inv.id))

    return render_template("stock/inventaire_saisie.html", inventaire=inv)


@stock_bp.route("/inventaire/<int:inventaire_id>/valider", methods=["POST"])
@login_required
@commercant_or_caissier_required
def inventaire_valider(inventaire_id):
    bid = current_user.boutique_id
    inv = InventaireSelectif.query.filter_by(id=inventaire_id, boutique_id=bid).first_or_404()

    for ligne in inv.lignes:
        if ligne.quantite_comptee is None:
            continue
        produit = ligne.produit
        avant = produit.quantite_stock
        if avant != ligne.quantite_comptee:
            produit.quantite_stock = ligne.quantite_comptee
            db.session.add(MouvementStock(
                boutique_id=bid, produit_id=produit.id, type_mouvement="ajustement_inventaire",
                quantite=ligne.quantite_comptee - avant, quantite_avant=avant, quantite_apres=ligne.quantite_comptee,
                utilisateur_id=current_user.id, reference_document=inv.reference,
                note="Ajustement suite inventaire sélectif"
            ))
    inv.statut = "valide"
    db.session.add(JournalActivite(boutique_id=bid, utilisateur_id=current_user.id, action=f"Inventaire {inv.reference} validé"))
    db.session.commit()
    flash("Inventaire validé, stock ajusté.", "success")
    return redirect(url_for("stock.inventaire_liste"))


@stock_bp.route("/inventaire/<int:inventaire_id>/imprimer")
@login_required
@commercant_or_caissier_required
def inventaire_imprimer(inventaire_id):
    bid = current_user.boutique_id
    inv = InventaireSelectif.query.filter_by(id=inventaire_id, boutique_id=bid).first_or_404()
    return render_template("stock/inventaire_impression.html", inventaire=inv, boutique=current_user.boutique)
