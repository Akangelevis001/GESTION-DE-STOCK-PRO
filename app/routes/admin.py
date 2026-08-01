from datetime import datetime, timedelta
import json
from io import BytesIO
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, send_file
from flask_login import login_required, current_user

from app.models import db, Boutique, Utilisateur, PaiementAbonnement, JournalActivite, Vente
from app.utils.decorators import super_admin_required
from app.utils.backup import exporter_tout, importer_tout, vider_base_en_gardant_admins

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
@login_required
@super_admin_required
def dashboard():
    boutiques = Boutique.query.order_by(Boutique.date_creation.desc()).all()
    total_boutiques = len(boutiques)
    actives = sum(1 for b in boutiques if b.compte_accessible())
    en_essai = sum(1 for b in boutiques if b.en_essai())
    verrouillees = total_boutiques - actives
    ca_potentiel_mensuel = sum(
        current_app.config["PALIERS_ABONNEMENT"].get(b.palier_abonnement, {}).get("prix", 0)
        for b in boutiques if b.abonnement_actif
    )
    return render_template(
        "admin/dashboard.html", boutiques=boutiques,
        total_boutiques=total_boutiques, actives=actives, en_essai=en_essai,
        verrouillees=verrouillees, ca_potentiel_mensuel=ca_potentiel_mensuel,
        paliers=current_app.config["PALIERS_ABONNEMENT"],
    )


@admin_bp.route("/boutique/<int:boutique_id>")
@login_required
@super_admin_required
def voir_boutique(boutique_id):
    boutique = Boutique.query.get_or_404(boutique_id)
    paiements = PaiementAbonnement.query.filter_by(boutique_id=boutique.id).order_by(PaiementAbonnement.date_paiement.desc()).all()
    nb_ventes = Vente.query.filter_by(boutique_id=boutique.id).count()
    return render_template("admin/boutique_detail.html", boutique=boutique, paiements=paiements,
                            nb_ventes=nb_ventes, paliers=current_app.config["PALIERS_ABONNEMENT"])


@admin_bp.route("/boutique/<int:boutique_id>/activer-abonnement", methods=["POST"])
@login_required
@super_admin_required
def activer_abonnement(boutique_id):
    boutique = Boutique.query.get_or_404(boutique_id)
    palier = request.form.get("palier", boutique.palier_abonnement)
    montant = current_app.config["PALIERS_ABONNEMENT"].get(palier, {}).get("prix", 0)
    reference = request.form.get("reference_paiement", "").strip()

    boutique.palier_abonnement = palier
    boutique.abonnement_actif = True
    boutique.compte_verrouille = False
    boutique.date_activation_abonnement = datetime.utcnow()
    boutique.date_expiration_abonnement = datetime.utcnow() + timedelta(days=current_app.config["CYCLE_ABONNEMENT_JOURS"])

    db.session.add(PaiementAbonnement(
        boutique_id=boutique.id, palier=palier, montant=montant,
        reference_paiement=reference, valide_par_utilisateur_id=current_user.id,
    ))
    db.session.add(JournalActivite(
        boutique_id=boutique.id, utilisateur_id=current_user.id,
        action=f"Admin a activé l'abonnement '{palier}' (30 jours)"
    ))
    db.session.commit()
    flash(f"Abonnement activé pour {boutique.nom} jusqu'au {boutique.date_expiration_abonnement.strftime('%d/%m/%Y')}.", "success")
    return redirect(url_for("admin.voir_boutique", boutique_id=boutique.id))


@admin_bp.route("/boutique/<int:boutique_id>/verrouiller", methods=["POST"])
@login_required
@super_admin_required
def verrouiller_boutique(boutique_id):
    boutique = Boutique.query.get_or_404(boutique_id)
    boutique.compte_verrouille = True
    db.session.add(JournalActivite(boutique_id=boutique.id, utilisateur_id=current_user.id, action="Admin a verrouillé le compte manuellement"))
    db.session.commit()
    flash(f"Compte de {boutique.nom} verrouillé.", "warning")
    return redirect(url_for("admin.voir_boutique", boutique_id=boutique.id))


@admin_bp.route("/boutique/<int:boutique_id>/deverrouiller", methods=["POST"])
@login_required
@super_admin_required
def deverrouiller_boutique(boutique_id):
    boutique = Boutique.query.get_or_404(boutique_id)
    boutique.compte_verrouille = False
    boutique.valide_par_admin = True
    db.session.add(JournalActivite(boutique_id=boutique.id, utilisateur_id=current_user.id, action="Admin a déverrouillé le compte"))
    db.session.commit()
    flash(f"Compte de {boutique.nom} déverrouillé.", "success")
    return redirect(url_for("admin.voir_boutique", boutique_id=boutique.id))


@admin_bp.route("/profil", methods=["GET", "POST"])
@login_required
@super_admin_required
def profil():
    if request.method == "POST":
        nouveau_nom = request.form.get("nom_utilisateur", "").strip()
        nouvel_email = request.form.get("email", "").strip()
        mot_de_passe_actuel = request.form.get("mot_de_passe_actuel", "")
        nouveau_mdp = request.form.get("nouveau_mot_de_passe", "")

        if not current_user.check_password(mot_de_passe_actuel):
            flash("Mot de passe actuel incorrect.", "danger")
            return redirect(url_for("admin.profil"))

        if nouveau_nom and nouveau_nom != current_user.nom_utilisateur:
            if Utilisateur.query.filter(Utilisateur.nom_utilisateur == nouveau_nom, Utilisateur.id != current_user.id).first():
                flash("Cet identifiant est déjà pris.", "danger")
                return redirect(url_for("admin.profil"))
            current_user.nom_utilisateur = nouveau_nom

        current_user.email = nouvel_email

        if nouveau_mdp:
            if len(nouveau_mdp) < 8:
                flash("Le nouveau mot de passe doit faire 8 caractères minimum.", "danger")
                return redirect(url_for("admin.profil"))
            current_user.set_password(nouveau_mdp)

        db.session.add(JournalActivite(utilisateur_id=current_user.id, action="Admin a modifié ses informations"))
        db.session.commit()
        flash("Informations mises à jour.", "success")
        return redirect(url_for("admin.profil"))

    return render_template("admin/profil.html")


@admin_bp.route("/journal")
@login_required
@super_admin_required
def journal():
    logs = JournalActivite.query.order_by(JournalActivite.date_action.desc()).limit(300).all()
    return render_template("admin/journal.html", logs=logs)


@admin_bp.route("/rapports")
@login_required
@super_admin_required
def rapports():
    boutique_id = request.args.get("boutique_id", "")
    type_document = request.args.get("type_document", "")
    statut_paiement = request.args.get("statut_paiement", "")
    date_debut = request.args.get("date_debut", "")
    date_fin = request.args.get("date_fin", "")

    query = Vente.query
    if boutique_id:
        query = query.filter(Vente.boutique_id == int(boutique_id))
    if type_document:
        query = query.filter(Vente.type_document == type_document)
    if statut_paiement:
        query = query.filter(Vente.statut_paiement == statut_paiement)
    if date_debut:
        try:
            query = query.filter(Vente.date_vente >= datetime.strptime(date_debut, "%Y-%m-%d"))
        except ValueError:
            pass
    if date_fin:
        try:
            query = query.filter(Vente.date_vente < datetime.strptime(date_fin, "%Y-%m-%d") + timedelta(days=1))
        except ValueError:
            pass

    ventes = query.order_by(Vente.date_vente.desc()).limit(1000).all()
    total = sum(v.montant_ttc for v in ventes)
    boutiques = Boutique.query.order_by(Boutique.nom).all()

    return render_template(
        "admin/rapports.html", ventes=ventes, total=total, boutiques=boutiques,
        filtres={
            "boutique_id": boutique_id, "type_document": type_document,
            "statut_paiement": statut_paiement, "date_debut": date_debut, "date_fin": date_fin,
        },
    )


@admin_bp.route("/rapports/imprimer")
@login_required
@super_admin_required
def rapports_imprimer():
    boutique_id = request.args.get("boutique_id", "")
    type_document = request.args.get("type_document", "")
    statut_paiement = request.args.get("statut_paiement", "")
    date_debut = request.args.get("date_debut", "")
    date_fin = request.args.get("date_fin", "")

    query = Vente.query
    if boutique_id:
        query = query.filter(Vente.boutique_id == int(boutique_id))
    if type_document:
        query = query.filter(Vente.type_document == type_document)
    if statut_paiement:
        query = query.filter(Vente.statut_paiement == statut_paiement)
    if date_debut:
        try:
            query = query.filter(Vente.date_vente >= datetime.strptime(date_debut, "%Y-%m-%d"))
        except ValueError:
            pass
    if date_fin:
        try:
            query = query.filter(Vente.date_vente < datetime.strptime(date_fin, "%Y-%m-%d") + timedelta(days=1))
        except ValueError:
            pass

    ventes = query.order_by(Vente.date_vente.desc()).limit(2000).all()
    total = sum(v.montant_ttc for v in ventes)
    boutique = Boutique.query.get(int(boutique_id)) if boutique_id else None

    return render_template(
        "admin/rapports_impression.html", ventes=ventes, total=total, boutique=boutique,
        date_debut=date_debut, date_fin=date_fin,
    )


@admin_bp.route("/sauvegarde")
@login_required
@super_admin_required
def sauvegarde():
    total_boutiques = Boutique.query.count()
    total_ventes = Vente.query.count()
    return render_template("admin/sauvegarde.html", total_boutiques=total_boutiques, total_ventes=total_ventes)


@admin_bp.route("/sauvegarde/exporter")
@login_required
@super_admin_required
def sauvegarde_exporter():
    data = exporter_tout()
    buffer = BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    db.session.add(JournalActivite(utilisateur_id=current_user.id, action="Sauvegarde complète de la base exportée par l'admin"))
    db.session.commit()
    nom_fichier = f"sauvegarde_complete_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.json"
    return send_file(buffer, mimetype="application/json", as_attachment=True, download_name=nom_fichier)


@admin_bp.route("/sauvegarde/importer", methods=["POST"])
@login_required
@super_admin_required
def sauvegarde_importer():
    mot_de_passe_actuel = request.form.get("mot_de_passe_actuel", "")
    if not current_user.check_password(mot_de_passe_actuel):
        flash("Mot de passe incorrect. Restauration annulée.", "danger")
        return redirect(url_for("admin.sauvegarde"))

    fichier = request.files.get("fichier_sauvegarde")
    if not fichier or not fichier.filename:
        flash("Veuillez sélectionner un fichier de sauvegarde.", "danger")
        return redirect(url_for("admin.sauvegarde"))

    try:
        data = json.loads(fichier.read().decode("utf-8"))
        if data.get("type") != "complet":
            raise ValueError("Ce fichier n'est pas une sauvegarde complète valide.")
        importer_tout(data)
        db.session.add(JournalActivite(utilisateur_id=current_user.id, action="Base de données complète restaurée par l'admin"))
        db.session.commit()
        flash("Restauration complète terminée avec succès. Toutes les données ont été remplacées.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Échec de la restauration : fichier invalide ou corrompu ({e}).", "danger")

    return redirect(url_for("admin.sauvegarde"))


@admin_bp.route("/sauvegarde/vider", methods=["POST"])
@login_required
@super_admin_required
def sauvegarde_vider():
    mot_de_passe_actuel = request.form.get("mot_de_passe_actuel", "")
    confirmation = request.form.get("confirmation", "").strip()

    if not current_user.check_password(mot_de_passe_actuel):
        flash("Mot de passe incorrect. Suppression annulée.", "danger")
        return redirect(url_for("admin.sauvegarde"))

    if confirmation != "SUPPRIMER":
        flash("Il fallait taper exactement SUPPRIMER pour confirmer. Suppression annulée.", "danger")
        return redirect(url_for("admin.sauvegarde"))

    vider_base_en_gardant_admins()
    db.session.add(JournalActivite(utilisateur_id=current_user.id, action="Base de données entièrement vidée par l'admin (comptes admin conservés)"))
    db.session.commit()
    flash("Base de données entièrement vidée. Tous les comptes administrateurs ont été conservés.", "success")
    return redirect(url_for("admin.sauvegarde"))
