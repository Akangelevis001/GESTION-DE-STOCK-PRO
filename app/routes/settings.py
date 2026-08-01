import base64
import json
from datetime import datetime
from io import BytesIO
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from flask_login import login_required, current_user

from app.models import db, JournalActivite, Utilisateur
from app.utils.decorators import commercant_only, commercant_or_caissier_required
from app.utils.backup import exporter_boutique, importer_boutique

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/caissiers", methods=["GET", "POST"])
@login_required
@commercant_only
def caissiers():
    bid = current_user.boutique_id
    if request.method == "POST":
        nom_utilisateur = request.form.get("nom_utilisateur", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")
        if len(nom_utilisateur) < 3 or len(mot_de_passe) < 8:
            flash("Identifiant (3 car. min) et mot de passe (8 car. min) requis.", "danger")
        elif Utilisateur.query.filter_by(nom_utilisateur=nom_utilisateur).first():
            flash("Cet identifiant est déjà utilisé.", "danger")
        else:
            caissier = Utilisateur(boutique_id=bid, nom_utilisateur=nom_utilisateur, role="caissier")
            caissier.set_password(mot_de_passe)
            db.session.add(caissier)
            db.session.add(JournalActivite(boutique_id=bid, utilisateur_id=current_user.id, action=f"Caissier '{nom_utilisateur}' créé"))
            db.session.commit()
            flash(f"Caissier '{nom_utilisateur}' créé.", "success")
        return redirect(url_for("settings.caissiers"))

    liste = Utilisateur.query.filter_by(boutique_id=bid, role="caissier").all()
    return render_template("settings/caissiers.html", caissiers=liste)


@settings_bp.route("/caissiers/<int:caissier_id>/desactiver", methods=["POST"])
@login_required
@commercant_only
def desactiver_caissier(caissier_id):
    bid = current_user.boutique_id
    caissier = Utilisateur.query.filter_by(id=caissier_id, boutique_id=bid, role="caissier").first_or_404()
    caissier.actif = not caissier.actif
    db.session.commit()
    flash("Statut du caissier mis à jour.", "info")
    return redirect(url_for("settings.caissiers"))


@settings_bp.route("/", methods=["GET", "POST"])
@login_required
@commercant_only
def boutique():
    b = current_user.boutique
    if request.method == "POST":
        b.nom = request.form.get("nom", b.nom).strip()
        b.adresse = request.form.get("adresse", "").strip()
        b.telephone = request.form.get("telephone", "").strip()
        b.email_contact = request.form.get("email_contact", "").strip()
        b.rccm = request.form.get("rccm", "").strip()
        b.regime_fiscal = request.form.get("regime_fiscal", "").strip()
        b.pied_de_page_facture = request.form.get("pied_de_page_facture", "").strip()
        b.devise = request.form.get("devise", "FCFA").strip() or "FCFA"
        b.numero_whatsapp_rapports = request.form.get("numero_whatsapp_rapports", "").strip()
        b.numero_sms_rapports = request.form.get("numero_sms_rapports", "").strip()

        logo_file = request.files.get("logo")
        if logo_file and logo_file.filename:
            contenu = logo_file.read()
            mime = logo_file.mimetype or "image/png"
            b.logo_base64 = f"data:{mime};base64,{base64.b64encode(contenu).decode()}"

        db.session.add(JournalActivite(boutique_id=b.id, utilisateur_id=current_user.id, action="Paramètres boutique modifiés"))
        db.session.commit()
        flash("Informations de la boutique mises à jour.", "success")
        return redirect(url_for("settings.boutique"))

    return render_template("settings/boutique.html", boutique=b)


@settings_bp.route("/fne", methods=["GET", "POST"])
@login_required
@commercant_only
def fne():
    b = current_user.boutique
    if request.method == "POST":
        b.fne_active = request.form.get("fne_active") == "on"
        b.fne_identifiant_entreprise = request.form.get("fne_identifiant_entreprise", "").strip()
        nouvelle_cle = request.form.get("fne_api_key", "").strip()
        if nouvelle_cle:
            b.fne_api_key = nouvelle_cle
        db.session.add(JournalActivite(boutique_id=b.id, utilisateur_id=current_user.id, action="Paramètres FNE modifiés"))
        db.session.commit()
        flash("Paramètres FNE enregistrés.", "success")
        return redirect(url_for("settings.fne"))

    return render_template("settings/fne.html", boutique=b)


@settings_bp.route("/mon-compte", methods=["GET", "POST"])
@login_required
@commercant_or_caissier_required
def mon_compte():
    if request.method == "POST":
        mot_de_passe_actuel = request.form.get("mot_de_passe_actuel", "")
        nouveau_mdp = request.form.get("nouveau_mot_de_passe", "")
        nouvel_email = request.form.get("email", "").strip()

        if not current_user.check_password(mot_de_passe_actuel):
            flash("Mot de passe actuel incorrect.", "danger")
            return redirect(url_for("settings.mon_compte"))

        current_user.email = nouvel_email
        if nouveau_mdp:
            if len(nouveau_mdp) < 8:
                flash("8 caractères minimum pour le nouveau mot de passe.", "danger")
                return redirect(url_for("settings.mon_compte"))
            current_user.set_password(nouveau_mdp)

        db.session.commit()
        flash("Compte mis à jour.", "success")
        return redirect(url_for("settings.mon_compte"))

    return render_template("settings/mon_compte.html")


@settings_bp.route("/sauvegarde", methods=["GET"])
@login_required
@commercant_only
def sauvegarde():
    return render_template("settings/sauvegarde.html")


@settings_bp.route("/sauvegarde/exporter")
@login_required
@commercant_only
def sauvegarde_exporter():
    boutique = current_user.boutique
    data = exporter_boutique(boutique)
    buffer = BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    db.session.add(JournalActivite(boutique_id=boutique.id, utilisateur_id=current_user.id, action="Sauvegarde de la boutique exportée"))
    db.session.commit()
    nom_fichier = f"sauvegarde_{boutique.slug}_{datetime.utcnow().strftime('%Y%m%d_%H%M')}.json"
    return send_file(buffer, mimetype="application/json", as_attachment=True, download_name=nom_fichier)


@settings_bp.route("/sauvegarde/importer", methods=["POST"])
@login_required
@commercant_only
def sauvegarde_importer():
    mot_de_passe_actuel = request.form.get("mot_de_passe_actuel", "")
    if not current_user.check_password(mot_de_passe_actuel):
        flash("Mot de passe incorrect. Restauration annulée.", "danger")
        return redirect(url_for("settings.sauvegarde"))

    fichier = request.files.get("fichier_sauvegarde")
    if not fichier or not fichier.filename:
        flash("Veuillez sélectionner un fichier de sauvegarde.", "danger")
        return redirect(url_for("settings.sauvegarde"))

    try:
        data = json.loads(fichier.read().decode("utf-8"))
        if data.get("type") != "boutique":
            raise ValueError("Ce fichier n'est pas une sauvegarde de boutique valide.")
        importer_boutique(current_user.boutique, data)
        db.session.add(JournalActivite(boutique_id=current_user.boutique_id, utilisateur_id=current_user.id,
                                        action="Boutique restaurée depuis une sauvegarde"))
        db.session.commit()
        flash("Restauration terminée avec succès. Toutes vos données ont été remplacées par celles de la sauvegarde.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Échec de la restauration : fichier invalide ou corrompu ({e}).", "danger")

    return redirect(url_for("settings.sauvegarde"))
