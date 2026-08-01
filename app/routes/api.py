from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user

from app.models import db, Produit, Vente, LigneVente, Client, MouvementStock, JournalActivite
from app.utils.decorators import commercant_or_caissier_required
from app.utils.numbering import prochain_numero
from app.utils.fne import soumettre_facture_fne, FneNonConfiguree

api_bp = Blueprint("api", __name__)


@api_bp.route("/produits/recherche")
@login_required
@commercant_or_caissier_required
def recherche_produits():
    bid = current_user.boutique_id
    q = request.args.get("q", "").strip()
    query = Produit.query.filter_by(boutique_id=bid, actif=True)
    if q:
        query = query.filter(Produit.nom.ilike(f"%{q}%"))
    produits = query.limit(30).all()
    return jsonify([{
        "id": p.id, "nom": p.nom, "prix_vente": p.prix_vente,
        "quantite_stock": p.quantite_stock, "unite": p.unite,
    } for p in produits])


@api_bp.route("/ventes", methods=["POST"])
@login_required
@commercant_or_caissier_required
def creer_vente():
    bid = current_user.boutique_id
    boutique = current_user.boutique
    data = request.get_json(force=True) or {}

    lignes_in = data.get("lignes", [])
    if not lignes_in:
        return jsonify({"erreur": "Aucun article dans la vente."}), 400

    type_document = data.get("type_document", "recu_caisse")
    if type_document not in ("facture", "devis", "recu_caisse"):
        type_document = "recu_caisse"

    # Vérification et verrouillage du stock (transaction atomique)
    lignes_valides = []
    for l in lignes_in:
        try:
            quantite = float(l.get("quantite", 0))
            prix_unitaire = float(l.get("prix_unitaire", 0))
        except (TypeError, ValueError):
            return jsonify({"erreur": "Ligne invalide."}), 400
        if quantite <= 0:
            continue

        produit = None
        produit_id = l.get("produit_id")
        if produit_id:
            produit = Produit.query.filter_by(id=produit_id, boutique_id=bid).first()
            if type_document != "devis":  # les devis ne décrémentent pas le stock
                if not produit or produit.quantite_stock < quantite:
                    nom = produit.nom if produit else l.get("designation", "?")
                    return jsonify({"erreur": f"Stock insuffisant pour '{nom}'."}), 400

        lignes_valides.append({
            "produit": produit,
            "designation": l.get("designation") or (produit.nom if produit else "Article"),
            "quantite": quantite,
            "prix_unitaire": prix_unitaire,
            "total_ligne": quantite * prix_unitaire,
        })

    if not lignes_valides:
        return jsonify({"erreur": "Aucun article valide."}), 400

    montant_ht = sum(l["total_ligne"] for l in lignes_valides)
    remise = float(data.get("remise", 0) or 0)
    taux_tva = float(data.get("taux_tva", 0) or 0)
    montant_tva = round((montant_ht - remise) * taux_tva / 100, 2)
    montant_ttc = round(montant_ht - remise + montant_tva, 2)
    montant_paye = float(data.get("montant_paye", montant_ttc) or 0)

    statut_paiement = "payee"
    if montant_paye <= 0:
        statut_paiement = "impayee"
    elif montant_paye < montant_ttc:
        statut_paiement = "partielle"

    client_id = data.get("client_id") or None
    client_nom_libre = (data.get("client_nom_libre") or "").strip() or "Client comptant"
    client_contact_libre = (data.get("client_contact_libre") or "").strip()

    vente = Vente(
        boutique_id=bid,
        numero_document=prochain_numero(bid, type_document),
        type_document=type_document,
        client_id=client_id,
        client_nom_libre=client_nom_libre,
        client_contact_libre=client_contact_libre,
        montant_ht=montant_ht, montant_tva=montant_tva, taux_tva=taux_tva,
        montant_ttc=montant_ttc, remise=remise, montant_paye=montant_paye,
        statut_paiement=statut_paiement,
        mode_paiement=data.get("mode_paiement", "especes"),
        utilisateur_id=current_user.id,
    )
    db.session.add(vente)
    db.session.flush()

    for l in lignes_valides:
        db.session.add(LigneVente(
            vente_id=vente.id, produit_id=l["produit"].id if l["produit"] else None,
            designation=l["designation"], quantite=l["quantite"],
            prix_unitaire=l["prix_unitaire"], total_ligne=l["total_ligne"],
        ))
        if l["produit"] and type_document != "devis":
            produit = l["produit"]
            avant = produit.quantite_stock
            produit.quantite_stock -= l["quantite"]
            db.session.add(MouvementStock(
                boutique_id=bid, produit_id=produit.id, type_mouvement="vente",
                quantite=-l["quantite"], quantite_avant=avant, quantite_apres=produit.quantite_stock,
                utilisateur_id=current_user.id, reference_document=vente.numero_document,
            ))

    # FNE (optionnelle, best-effort — n'empêche jamais la vente si ça échoue)
    if type_document == "facture" and boutique.fne_active:
        try:
            succes, reference, statut = soumettre_facture_fne(boutique, vente)
            vente.fne_soumise = True
            vente.fne_reference = reference
            vente.fne_statut = statut
        except FneNonConfiguree:
            vente.fne_statut = "non_configuree"

    db.session.add(JournalActivite(boutique_id=bid, utilisateur_id=current_user.id,
                                    action=f"{type_document} {vente.numero_document} créé(e) - {montant_ttc:.0f} FCFA"))
    db.session.commit()

    return jsonify({"succes": True, "vente_id": vente.id, "numero_document": vente.numero_document}), 201


@api_bp.route("/clients", methods=["POST"])
@login_required
@commercant_or_caissier_required
def creer_client():
    data = request.get_json(force=True) or {}
    nom = (data.get("nom") or "").strip()
    if not nom:
        return jsonify({"erreur": "Nom requis."}), 400
    client = Client(boutique_id=current_user.boutique_id, nom=nom,
                     telephone=data.get("telephone", ""), adresse=data.get("adresse", ""),
                     email=data.get("email", ""))
    db.session.add(client)
    db.session.commit()
    return jsonify({"id": client.id, "nom": client.nom}), 201
