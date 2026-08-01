"""
Sauvegarde / restauration des données.

- Côté commerçant : export/import JSON limité STRICTEMENT à sa propre boutique
  (isolation multi-tenant respectée : jamais d'accès aux autres boutiques).
- Côté admin : export/import/purge de la base de données complète.
"""
from datetime import datetime

from app.models import (
    db, Boutique, Utilisateur, CategorieProduit, Produit, MouvementStock,
    InventaireSelectif, LigneInventaire, Client, Vente, LigneVente,
    PaiementAbonnement, JournalActivite,
)


def _dt(v):
    return v.isoformat() if v else None


def _parse_dt(v):
    return datetime.fromisoformat(v) if v else None


# ==================== SAUVEGARDE BOUTIQUE (commerçant) ====================

def exporter_boutique(boutique):
    return {
        "version": 1, "type": "boutique", "genere_le": datetime.utcnow().isoformat(),
        "nom_boutique_origine": boutique.nom,
        "boutique": {
            "nom": boutique.nom, "adresse": boutique.adresse, "telephone": boutique.telephone,
            "email_contact": boutique.email_contact, "rccm": boutique.rccm,
            "regime_fiscal": boutique.regime_fiscal, "logo_base64": boutique.logo_base64,
            "pied_de_page_facture": boutique.pied_de_page_facture, "devise": boutique.devise,
            "numero_whatsapp_rapports": boutique.numero_whatsapp_rapports,
            "numero_sms_rapports": boutique.numero_sms_rapports,
        },
        "categories": [{"id": c.id, "nom": c.nom} for c in CategorieProduit.query.filter_by(boutique_id=boutique.id)],
        "produits": [{
            "id": p.id, "nom": p.nom, "reference": p.reference, "categorie_id": p.categorie_id,
            "prix_achat": p.prix_achat, "prix_vente": p.prix_vente, "quantite_stock": p.quantite_stock,
            "seuil_alerte": p.seuil_alerte, "unite": p.unite, "actif": p.actif,
        } for p in Produit.query.filter_by(boutique_id=boutique.id)],
        "clients": [{
            "id": c.id, "nom": c.nom, "telephone": c.telephone, "adresse": c.adresse, "email": c.email,
        } for c in Client.query.filter_by(boutique_id=boutique.id)],
        "ventes": [{
            "id": v.id, "numero_document": v.numero_document, "type_document": v.type_document,
            "client_id": v.client_id, "client_nom_libre": v.client_nom_libre,
            "client_contact_libre": v.client_contact_libre,
            "montant_ht": v.montant_ht, "montant_tva": v.montant_tva, "taux_tva": v.taux_tva,
            "montant_ttc": v.montant_ttc, "remise": v.remise, "montant_paye": v.montant_paye,
            "statut_paiement": v.statut_paiement, "mode_paiement": v.mode_paiement,
            "date_vente": _dt(v.date_vente),
            "fne_soumise": v.fne_soumise, "fne_reference": v.fne_reference, "fne_statut": v.fne_statut,
            "lignes": [{
                "produit_id": l.produit_id, "designation": l.designation, "quantite": l.quantite,
                "prix_unitaire": l.prix_unitaire, "total_ligne": l.total_ligne,
            } for l in v.lignes],
        } for v in Vente.query.filter_by(boutique_id=boutique.id)],
        "mouvements_stock": [{
            "produit_id": m.produit_id, "type_mouvement": m.type_mouvement, "quantite": m.quantite,
            "quantite_avant": m.quantite_avant, "quantite_apres": m.quantite_apres,
            "reference_document": m.reference_document, "date_mouvement": _dt(m.date_mouvement),
            "note": m.note,
        } for m in MouvementStock.query.filter_by(boutique_id=boutique.id)],
        "inventaires": [{
            "reference": i.reference, "date_inventaire": _dt(i.date_inventaire), "statut": i.statut,
            "lignes": [{
                "produit_id": l.produit_id, "quantite_theorique": l.quantite_theorique,
                "quantite_comptee": l.quantite_comptee, "ecart": l.ecart,
            } for l in i.lignes],
        } for i in InventaireSelectif.query.filter_by(boutique_id=boutique.id)],
        "caissiers": [{
            "nom_utilisateur": u.nom_utilisateur, "email": u.email,
            "mot_de_passe_hash": u.mot_de_passe_hash, "actif": u.actif,
        } for u in Utilisateur.query.filter_by(boutique_id=boutique.id, role="caissier")],
    }


def importer_boutique(boutique, data):
    """Remplace toutes les données de CETTE boutique uniquement (produits, ventes,
    stock, clients, inventaires, caissiers). N'affecte jamais les autres boutiques."""
    bid = boutique.id

    vente_ids = [v.id for v in Vente.query.filter_by(boutique_id=bid).all()]
    if vente_ids:
        LigneVente.query.filter(LigneVente.vente_id.in_(vente_ids)).delete(synchronize_session=False)
    Vente.query.filter_by(boutique_id=bid).delete(synchronize_session=False)

    inv_ids = [i.id for i in InventaireSelectif.query.filter_by(boutique_id=bid).all()]
    if inv_ids:
        LigneInventaire.query.filter(LigneInventaire.inventaire_id.in_(inv_ids)).delete(synchronize_session=False)
    InventaireSelectif.query.filter_by(boutique_id=bid).delete(synchronize_session=False)

    MouvementStock.query.filter_by(boutique_id=bid).delete(synchronize_session=False)
    Produit.query.filter_by(boutique_id=bid).delete(synchronize_session=False)
    CategorieProduit.query.filter_by(boutique_id=bid).delete(synchronize_session=False)
    Client.query.filter_by(boutique_id=bid).delete(synchronize_session=False)
    Utilisateur.query.filter_by(boutique_id=bid, role="caissier").delete(synchronize_session=False)
    db.session.flush()

    b = data.get("boutique", {})
    for champ in ["nom", "adresse", "telephone", "email_contact", "rccm", "regime_fiscal",
                  "logo_base64", "pied_de_page_facture", "devise",
                  "numero_whatsapp_rapports", "numero_sms_rapports"]:
        if champ in b:
            setattr(boutique, champ, b[champ])

    map_categorie = {}
    for c in data.get("categories", []):
        nouvelle = CategorieProduit(boutique_id=bid, nom=c["nom"])
        db.session.add(nouvelle)
        db.session.flush()
        map_categorie[c["id"]] = nouvelle.id

    map_produit = {}
    for p in data.get("produits", []):
        nouveau = Produit(
            boutique_id=bid, nom=p["nom"], reference=p.get("reference", ""),
            categorie_id=map_categorie.get(p.get("categorie_id")),
            prix_achat=p.get("prix_achat", 0), prix_vente=p.get("prix_vente", 0),
            quantite_stock=p.get("quantite_stock", 0), seuil_alerte=p.get("seuil_alerte", 5),
            unite=p.get("unite", "pièce"), actif=p.get("actif", True),
        )
        db.session.add(nouveau)
        db.session.flush()
        map_produit[p["id"]] = nouveau.id

    map_client = {}
    for c in data.get("clients", []):
        nouveau = Client(boutique_id=bid, nom=c["nom"], telephone=c.get("telephone", ""),
                          adresse=c.get("adresse", ""), email=c.get("email", ""))
        db.session.add(nouveau)
        db.session.flush()
        map_client[c["id"]] = nouveau.id

    for v in data.get("ventes", []):
        nouvelle_vente = Vente(
            boutique_id=bid, numero_document=v["numero_document"], type_document=v["type_document"],
            client_id=map_client.get(v.get("client_id")), client_nom_libre=v.get("client_nom_libre", ""),
            client_contact_libre=v.get("client_contact_libre", ""),
            montant_ht=v.get("montant_ht", 0), montant_tva=v.get("montant_tva", 0),
            taux_tva=v.get("taux_tva", 0), montant_ttc=v.get("montant_ttc", 0),
            remise=v.get("remise", 0), montant_paye=v.get("montant_paye", 0),
            statut_paiement=v.get("statut_paiement", "payee"), mode_paiement=v.get("mode_paiement", "especes"),
            date_vente=_parse_dt(v.get("date_vente")) or datetime.utcnow(),
            fne_soumise=v.get("fne_soumise", False), fne_reference=v.get("fne_reference", ""),
            fne_statut=v.get("fne_statut", ""),
        )
        db.session.add(nouvelle_vente)
        db.session.flush()
        for l in v.get("lignes", []):
            db.session.add(LigneVente(
                vente_id=nouvelle_vente.id, produit_id=map_produit.get(l.get("produit_id")),
                designation=l["designation"], quantite=l["quantite"],
                prix_unitaire=l["prix_unitaire"], total_ligne=l["total_ligne"],
            ))

    for m in data.get("mouvements_stock", []):
        produit_id = map_produit.get(m.get("produit_id"))
        if not produit_id:
            continue
        db.session.add(MouvementStock(
            boutique_id=bid, produit_id=produit_id, type_mouvement=m["type_mouvement"],
            quantite=m["quantite"], quantite_avant=m.get("quantite_avant"),
            quantite_apres=m.get("quantite_apres"), reference_document=m.get("reference_document", ""),
            date_mouvement=_parse_dt(m.get("date_mouvement")) or datetime.utcnow(), note=m.get("note", ""),
        ))

    for i in data.get("inventaires", []):
        nouvel_inv = InventaireSelectif(
            boutique_id=bid, reference=i["reference"],
            date_inventaire=_parse_dt(i.get("date_inventaire")) or datetime.utcnow(),
            statut=i.get("statut", "en_cours"),
        )
        db.session.add(nouvel_inv)
        db.session.flush()
        for l in i.get("lignes", []):
            produit_id = map_produit.get(l.get("produit_id"))
            if not produit_id:
                continue
            db.session.add(LigneInventaire(
                inventaire_id=nouvel_inv.id, produit_id=produit_id,
                quantite_theorique=l.get("quantite_theorique"), quantite_comptee=l.get("quantite_comptee"),
                ecart=l.get("ecart"),
            ))

    for c in data.get("caissiers", []):
        if Utilisateur.query.filter_by(nom_utilisateur=c["nom_utilisateur"]).first():
            continue
        nouveau = Utilisateur(boutique_id=bid, nom_utilisateur=c["nom_utilisateur"],
                               email=c.get("email", ""), role="caissier", actif=c.get("actif", True))
        nouveau.mot_de_passe_hash = c["mot_de_passe_hash"]
        db.session.add(nouveau)

    db.session.commit()


# ==================== SAUVEGARDE COMPLÈTE (admin) ====================

def exporter_tout():
    return {
        "version": 1, "type": "complet", "genere_le": datetime.utcnow().isoformat(),
        "boutiques": [{
            "id": b.id, "nom": b.nom, "slug": b.slug, "adresse": b.adresse, "telephone": b.telephone,
            "email_contact": b.email_contact, "rccm": b.rccm, "regime_fiscal": b.regime_fiscal,
            "logo_base64": b.logo_base64, "pied_de_page_facture": b.pied_de_page_facture, "devise": b.devise,
            "date_creation": _dt(b.date_creation), "fin_essai_gratuit": _dt(b.fin_essai_gratuit),
            "palier_abonnement": b.palier_abonnement, "abonnement_actif": b.abonnement_actif,
            "date_activation_abonnement": _dt(b.date_activation_abonnement),
            "date_expiration_abonnement": _dt(b.date_expiration_abonnement),
            "compte_verrouille": b.compte_verrouille, "valide_par_admin": b.valide_par_admin,
            "fne_active": b.fne_active, "fne_api_key": b.fne_api_key,
            "fne_identifiant_entreprise": b.fne_identifiant_entreprise,
            "numero_whatsapp_rapports": b.numero_whatsapp_rapports, "numero_sms_rapports": b.numero_sms_rapports,
        } for b in Boutique.query.all()],
        "utilisateurs": [{
            "id": u.id, "boutique_id": u.boutique_id, "nom_utilisateur": u.nom_utilisateur, "email": u.email,
            "mot_de_passe_hash": u.mot_de_passe_hash, "role": u.role, "actif": u.actif,
            "date_creation": _dt(u.date_creation),
        } for u in Utilisateur.query.all()],
        "categories": [{"id": c.id, "boutique_id": c.boutique_id, "nom": c.nom} for c in CategorieProduit.query.all()],
        "produits": [{
            "id": p.id, "boutique_id": p.boutique_id, "nom": p.nom, "reference": p.reference,
            "categorie_id": p.categorie_id, "prix_achat": p.prix_achat, "prix_vente": p.prix_vente,
            "quantite_stock": p.quantite_stock, "seuil_alerte": p.seuil_alerte, "unite": p.unite,
            "actif": p.actif, "date_creation": _dt(p.date_creation),
        } for p in Produit.query.all()],
        "mouvements_stock": [{
            "id": m.id, "boutique_id": m.boutique_id, "produit_id": m.produit_id,
            "type_mouvement": m.type_mouvement, "quantite": m.quantite, "quantite_avant": m.quantite_avant,
            "quantite_apres": m.quantite_apres, "reference_document": m.reference_document,
            "utilisateur_id": m.utilisateur_id, "date_mouvement": _dt(m.date_mouvement), "note": m.note,
        } for m in MouvementStock.query.all()],
        "clients": [{
            "id": c.id, "boutique_id": c.boutique_id, "nom": c.nom, "telephone": c.telephone,
            "adresse": c.adresse, "email": c.email,
        } for c in Client.query.all()],
        "inventaires": [{
            "id": i.id, "boutique_id": i.boutique_id, "reference": i.reference,
            "date_inventaire": _dt(i.date_inventaire), "utilisateur_id": i.utilisateur_id, "statut": i.statut,
        } for i in InventaireSelectif.query.all()],
        "lignes_inventaire": [{
            "id": l.id, "inventaire_id": l.inventaire_id, "produit_id": l.produit_id,
            "quantite_theorique": l.quantite_theorique, "quantite_comptee": l.quantite_comptee, "ecart": l.ecart,
        } for l in LigneInventaire.query.all()],
        "ventes": [{
            "id": v.id, "boutique_id": v.boutique_id, "numero_document": v.numero_document,
            "type_document": v.type_document, "client_id": v.client_id, "client_nom_libre": v.client_nom_libre,
            "client_contact_libre": v.client_contact_libre, "montant_ht": v.montant_ht,
            "montant_tva": v.montant_tva, "taux_tva": v.taux_tva, "montant_ttc": v.montant_ttc,
            "remise": v.remise, "montant_paye": v.montant_paye, "statut_paiement": v.statut_paiement,
            "mode_paiement": v.mode_paiement, "utilisateur_id": v.utilisateur_id, "date_vente": _dt(v.date_vente),
            "fne_soumise": v.fne_soumise, "fne_reference": v.fne_reference, "fne_statut": v.fne_statut,
        } for v in Vente.query.all()],
        "lignes_vente": [{
            "id": l.id, "vente_id": l.vente_id, "produit_id": l.produit_id, "designation": l.designation,
            "quantite": l.quantite, "prix_unitaire": l.prix_unitaire, "total_ligne": l.total_ligne,
        } for l in LigneVente.query.all()],
        "paiements_abonnement": [{
            "id": p.id, "boutique_id": p.boutique_id, "palier": p.palier, "montant": p.montant,
            "date_paiement": _dt(p.date_paiement), "reference_paiement": p.reference_paiement,
            "valide_par_utilisateur_id": p.valide_par_utilisateur_id, "note": p.note,
        } for p in PaiementAbonnement.query.all()],
        "journal_activite": [{
            "id": j.id, "boutique_id": j.boutique_id, "utilisateur_id": j.utilisateur_id, "action": j.action,
            "adresse_ip": j.adresse_ip, "date_action": _dt(j.date_action),
        } for j in JournalActivite.query.all()],
    }


def _vider_toutes_tables():
    """Supprime tout, dans l'ordre respectant les clés étrangères."""
    LigneVente.query.delete(synchronize_session=False)
    Vente.query.delete(synchronize_session=False)
    LigneInventaire.query.delete(synchronize_session=False)
    InventaireSelectif.query.delete(synchronize_session=False)
    MouvementStock.query.delete(synchronize_session=False)
    JournalActivite.query.delete(synchronize_session=False)
    PaiementAbonnement.query.delete(synchronize_session=False)
    Produit.query.delete(synchronize_session=False)
    CategorieProduit.query.delete(synchronize_session=False)
    Client.query.delete(synchronize_session=False)
    Utilisateur.query.delete(synchronize_session=False)
    Boutique.query.delete(synchronize_session=False)
    db.session.flush()


def importer_tout(data):
    """Remplace INTÉGRALEMENT le contenu de la base par celui de la sauvegarde
    (tous les identifiants d'origine sont conservés)."""
    _vider_toutes_tables()

    for b in data.get("boutiques", []):
        db.session.add(Boutique(
            id=b["id"], nom=b["nom"], slug=b["slug"], adresse=b.get("adresse", ""),
            telephone=b.get("telephone", ""), email_contact=b.get("email_contact", ""),
            rccm=b.get("rccm", ""), regime_fiscal=b.get("regime_fiscal", ""),
            logo_base64=b.get("logo_base64", ""), pied_de_page_facture=b.get("pied_de_page_facture", ""),
            devise=b.get("devise", "FCFA"),
            date_creation=_parse_dt(b.get("date_creation")) or datetime.utcnow(),
            fin_essai_gratuit=_parse_dt(b.get("fin_essai_gratuit")) or datetime.utcnow(),
            palier_abonnement=b.get("palier_abonnement", "standard"),
            abonnement_actif=b.get("abonnement_actif", False),
            date_activation_abonnement=_parse_dt(b.get("date_activation_abonnement")),
            date_expiration_abonnement=_parse_dt(b.get("date_expiration_abonnement")),
            compte_verrouille=b.get("compte_verrouille", False),
            valide_par_admin=b.get("valide_par_admin", True),
            fne_active=b.get("fne_active", False), fne_api_key=b.get("fne_api_key", ""),
            fne_identifiant_entreprise=b.get("fne_identifiant_entreprise", ""),
            numero_whatsapp_rapports=b.get("numero_whatsapp_rapports", ""),
            numero_sms_rapports=b.get("numero_sms_rapports", ""),
        ))
    db.session.flush()

    for u in data.get("utilisateurs", []):
        nouveau = Utilisateur(
            id=u["id"], boutique_id=u.get("boutique_id"), nom_utilisateur=u["nom_utilisateur"],
            email=u.get("email", ""), role=u.get("role", "commercant"), actif=u.get("actif", True),
            date_creation=_parse_dt(u.get("date_creation")) or datetime.utcnow(),
        )
        nouveau.mot_de_passe_hash = u["mot_de_passe_hash"]
        db.session.add(nouveau)
    db.session.flush()

    for c in data.get("categories", []):
        db.session.add(CategorieProduit(id=c["id"], boutique_id=c["boutique_id"], nom=c["nom"]))
    db.session.flush()

    for p in data.get("produits", []):
        db.session.add(Produit(
            id=p["id"], boutique_id=p["boutique_id"], nom=p["nom"], reference=p.get("reference", ""),
            categorie_id=p.get("categorie_id"), prix_achat=p.get("prix_achat", 0),
            prix_vente=p.get("prix_vente", 0), quantite_stock=p.get("quantite_stock", 0),
            seuil_alerte=p.get("seuil_alerte", 5), unite=p.get("unite", "pièce"), actif=p.get("actif", True),
            date_creation=_parse_dt(p.get("date_creation")) or datetime.utcnow(),
        ))
    db.session.flush()

    for c in data.get("clients", []):
        db.session.add(Client(id=c["id"], boutique_id=c["boutique_id"], nom=c["nom"],
                               telephone=c.get("telephone", ""), adresse=c.get("adresse", ""),
                               email=c.get("email", "")))

    for v in data.get("ventes", []):
        db.session.add(Vente(
            id=v["id"], boutique_id=v["boutique_id"], numero_document=v["numero_document"],
            type_document=v["type_document"], client_id=v.get("client_id"),
            client_nom_libre=v.get("client_nom_libre", ""), client_contact_libre=v.get("client_contact_libre", ""),
            montant_ht=v.get("montant_ht", 0), montant_tva=v.get("montant_tva", 0),
            taux_tva=v.get("taux_tva", 0), montant_ttc=v.get("montant_ttc", 0),
            remise=v.get("remise", 0), montant_paye=v.get("montant_paye", 0),
            statut_paiement=v.get("statut_paiement", "payee"), mode_paiement=v.get("mode_paiement", "especes"),
            utilisateur_id=v.get("utilisateur_id"), date_vente=_parse_dt(v.get("date_vente")) or datetime.utcnow(),
            fne_soumise=v.get("fne_soumise", False), fne_reference=v.get("fne_reference", ""),
            fne_statut=v.get("fne_statut", ""),
        ))
    db.session.flush()

    for l in data.get("lignes_vente", []):
        db.session.add(LigneVente(id=l["id"], vente_id=l["vente_id"], produit_id=l.get("produit_id"),
                                   designation=l["designation"], quantite=l["quantite"],
                                   prix_unitaire=l["prix_unitaire"], total_ligne=l["total_ligne"]))

    for i in data.get("inventaires", []):
        db.session.add(InventaireSelectif(
            id=i["id"], boutique_id=i["boutique_id"], reference=i["reference"],
            date_inventaire=_parse_dt(i.get("date_inventaire")) or datetime.utcnow(),
            utilisateur_id=i.get("utilisateur_id"), statut=i.get("statut", "en_cours"),
        ))
    db.session.flush()

    for l in data.get("lignes_inventaire", []):
        db.session.add(LigneInventaire(id=l["id"], inventaire_id=l["inventaire_id"], produit_id=l["produit_id"],
                                        quantite_theorique=l.get("quantite_theorique"),
                                        quantite_comptee=l.get("quantite_comptee"), ecart=l.get("ecart")))

    for m in data.get("mouvements_stock", []):
        db.session.add(MouvementStock(
            id=m["id"], boutique_id=m["boutique_id"], produit_id=m["produit_id"],
            type_mouvement=m["type_mouvement"], quantite=m["quantite"], quantite_avant=m.get("quantite_avant"),
            quantite_apres=m.get("quantite_apres"), reference_document=m.get("reference_document", ""),
            utilisateur_id=m.get("utilisateur_id"),
            date_mouvement=_parse_dt(m.get("date_mouvement")) or datetime.utcnow(), note=m.get("note", ""),
        ))

    for p in data.get("paiements_abonnement", []):
        db.session.add(PaiementAbonnement(
            id=p["id"], boutique_id=p["boutique_id"], palier=p.get("palier"), montant=p.get("montant"),
            date_paiement=_parse_dt(p.get("date_paiement")) or datetime.utcnow(),
            reference_paiement=p.get("reference_paiement", ""),
            valide_par_utilisateur_id=p.get("valide_par_utilisateur_id"), note=p.get("note", ""),
        ))

    for j in data.get("journal_activite", []):
        db.session.add(JournalActivite(
            id=j["id"], boutique_id=j.get("boutique_id"), utilisateur_id=j.get("utilisateur_id"),
            action=j["action"], adresse_ip=j.get("adresse_ip", ""),
            date_action=_parse_dt(j.get("date_action")) or datetime.utcnow(),
        ))

    db.session.commit()


def vider_base_en_gardant_admins():
    """Supprime TOUT (boutiques, commerçants, ventes, stock, clients...) mais
    conserve les comptes super-administrateurs pour ne jamais perdre l'accès."""
    admins = [{
        "id": a.id, "nom_utilisateur": a.nom_utilisateur, "email": a.email,
        "mot_de_passe_hash": a.mot_de_passe_hash, "actif": a.actif, "date_creation": a.date_creation,
    } for a in Utilisateur.query.filter_by(role="super_admin").all()]

    _vider_toutes_tables()

    for a in admins:
        u = Utilisateur(id=a["id"], boutique_id=None, nom_utilisateur=a["nom_utilisateur"],
                         email=a["email"], role="super_admin", actif=a["actif"], date_creation=a["date_creation"])
        u.mot_de_passe_hash = a["mot_de_passe_hash"]
        db.session.add(u)

    db.session.commit()
