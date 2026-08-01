from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def now():
    return datetime.utcnow()


class Boutique(db.Model):
    """Chaque commerçant = une Boutique (tenant). Toutes les données métier
    sont rattachées à boutique_id -> isolation stricte multi-tenant."""
    __tablename__ = "boutiques"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False)

    # Infos personnalisées affichées sur le logiciel + toutes les impressions
    adresse = db.Column(db.String(255), default="")
    telephone = db.Column(db.String(50), default="")
    email_contact = db.Column(db.String(150), default="")
    rccm = db.Column(db.String(100), default="")
    regime_fiscal = db.Column(db.String(100), default="")
    logo_base64 = db.Column(db.Text, default="")
    pied_de_page_facture = db.Column(db.Text, default="Merci pour votre confiance.")
    devise = db.Column(db.String(10), default="FCFA")

    # Abonnement / verrouillage
    date_creation = db.Column(db.DateTime, default=now)
    fin_essai_gratuit = db.Column(db.DateTime, default=lambda: now() + timedelta(days=7))
    palier_abonnement = db.Column(db.String(20), default="standard")
    abonnement_actif = db.Column(db.Boolean, default=False)
    date_activation_abonnement = db.Column(db.DateTime, nullable=True)
    date_expiration_abonnement = db.Column(db.DateTime, nullable=True)
    compte_verrouille = db.Column(db.Boolean, default=False)
    valide_par_admin = db.Column(db.Boolean, default=True)  # admin peut suspendre en urgence

    # FNE (optionnel, par boutique)
    fne_active = db.Column(db.Boolean, default=False)
    fne_api_key = db.Column(db.String(255), default="")
    fne_identifiant_entreprise = db.Column(db.String(120), default="")

    # Notifications
    numero_whatsapp_rapports = db.Column(db.String(50), default="")
    numero_sms_rapports = db.Column(db.String(50), default="")

    utilisateurs = db.relationship("Utilisateur", backref="boutique", lazy="dynamic")
    produits = db.relationship("Produit", backref="boutique", lazy="dynamic")
    ventes = db.relationship("Vente", backref="boutique", lazy="dynamic")

    def en_essai(self):
        return not self.abonnement_actif and now() <= self.fin_essai_gratuit

    def jours_restants_essai(self):
        delta = self.fin_essai_gratuit - now()
        return max(0, delta.days)

    def jours_restants_abonnement(self):
        if not self.date_expiration_abonnement:
            return 0
        delta = self.date_expiration_abonnement - now()
        return max(0, delta.days)

    def compte_accessible(self):
        """Logique centrale de verrouillage : essai valide OU abonnement actif non expiré,
        ET pas suspendu manuellement par l'admin."""
        if self.compte_verrouille or not self.valide_par_admin:
            return False
        if self.en_essai():
            return True
        if self.abonnement_actif and self.date_expiration_abonnement and now() <= self.date_expiration_abonnement:
            return True
        return False


class Utilisateur(db.Model, UserMixin):
    __tablename__ = "utilisateurs"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=True)  # null pour super-admin

    nom_utilisateur = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(150), default="")
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="commercant")  # super_admin | commercant | caissier
    actif = db.Column(db.Boolean, default=True)

    tentatives_echouees = db.Column(db.Integer, default=0)
    verrouille_jusqu_a = db.Column(db.DateTime, nullable=True)
    date_creation = db.Column(db.DateTime, default=now)

    def set_password(self, mot_de_passe):
        self.mot_de_passe_hash = generate_password_hash(mot_de_passe)

    def check_password(self, mot_de_passe):
        return check_password_hash(self.mot_de_passe_hash, mot_de_passe)

    def is_super_admin(self):
        return self.role == "super_admin"


class CategorieProduit(db.Model):
    __tablename__ = "categories_produits"
    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    nom = db.Column(db.String(100), nullable=False)


class Produit(db.Model):
    __tablename__ = "produits"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)

    nom = db.Column(db.String(150), nullable=False)
    reference = db.Column(db.String(80), default="")
    categorie_id = db.Column(db.Integer, db.ForeignKey("categories_produits.id"), nullable=True)
    prix_achat = db.Column(db.Float, default=0)
    prix_vente = db.Column(db.Float, nullable=False, default=0)
    quantite_stock = db.Column(db.Float, default=0)
    seuil_alerte = db.Column(db.Float, default=5)
    unite = db.Column(db.String(30), default="pièce")
    actif = db.Column(db.Boolean, default=True)
    date_creation = db.Column(db.DateTime, default=now)

    def en_rupture(self):
        return self.quantite_stock <= 0

    def en_alerte(self):
        return 0 < self.quantite_stock <= self.seuil_alerte


class MouvementStock(db.Model):
    """Historique de tous les mouvements (vente, réapprovisionnement, ajustement d'inventaire)."""
    __tablename__ = "mouvements_stock"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    produit_id = db.Column(db.Integer, db.ForeignKey("produits.id"), nullable=False)
    type_mouvement = db.Column(db.String(30), nullable=False)  # vente | reappro | ajustement_inventaire | initial
    quantite = db.Column(db.Float, nullable=False)  # négatif = sortie, positif = entrée
    quantite_avant = db.Column(db.Float)
    quantite_apres = db.Column(db.Float)
    reference_document = db.Column(db.String(100), default="")
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    date_mouvement = db.Column(db.DateTime, default=now)
    note = db.Column(db.String(255), default="")

    produit = db.relationship("Produit")


class InventaireSelectif(db.Model):
    """Session d'inventaire physique sur une sélection de produits (comptage vs stock théorique)."""
    __tablename__ = "inventaires_selectifs"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    reference = db.Column(db.String(50), nullable=False)
    date_inventaire = db.Column(db.DateTime, default=now)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    statut = db.Column(db.String(20), default="en_cours")  # en_cours | valide

    lignes = db.relationship("LigneInventaire", backref="inventaire", lazy="dynamic")


class LigneInventaire(db.Model):
    __tablename__ = "lignes_inventaire"
    id = db.Column(db.Integer, primary_key=True)
    inventaire_id = db.Column(db.Integer, db.ForeignKey("inventaires_selectifs.id"), nullable=False)
    produit_id = db.Column(db.Integer, db.ForeignKey("produits.id"), nullable=False)
    quantite_theorique = db.Column(db.Float)
    quantite_comptee = db.Column(db.Float)
    ecart = db.Column(db.Float)

    produit = db.relationship("Produit")


class Client(db.Model):
    __tablename__ = "clients"
    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    nom = db.Column(db.String(150), nullable=False)
    telephone = db.Column(db.String(50), default="")
    adresse = db.Column(db.String(255), default="")
    email = db.Column(db.String(150), default="")


class Vente(db.Model):
    """Facture / vente caisse. type_document: facture | devis | recu_caisse"""
    __tablename__ = "ventes"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    numero_document = db.Column(db.String(50), nullable=False)
    type_document = db.Column(db.String(20), default="facture")  # facture | devis | recu_caisse
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=True)
    client_nom_libre = db.Column(db.String(150), default="Client comptant")
    client_contact_libre = db.Column(db.String(100), default="")

    montant_ht = db.Column(db.Float, default=0)
    montant_tva = db.Column(db.Float, default=0)
    taux_tva = db.Column(db.Float, default=0)
    montant_ttc = db.Column(db.Float, default=0)
    remise = db.Column(db.Float, default=0)
    montant_paye = db.Column(db.Float, default=0)
    statut_paiement = db.Column(db.String(20), default="payee")  # payee | partielle | impayee
    mode_paiement = db.Column(db.String(30), default="especes")

    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    date_vente = db.Column(db.DateTime, default=now)

    # FNE
    fne_soumise = db.Column(db.Boolean, default=False)
    fne_reference = db.Column(db.String(120), default="")
    fne_statut = db.Column(db.String(30), default="")

    lignes = db.relationship("LigneVente", backref="vente", lazy="dynamic", cascade="all, delete-orphan")
    client = db.relationship("Client")


class LigneVente(db.Model):
    __tablename__ = "lignes_vente"
    id = db.Column(db.Integer, primary_key=True)
    vente_id = db.Column(db.Integer, db.ForeignKey("ventes.id"), nullable=False)
    produit_id = db.Column(db.Integer, db.ForeignKey("produits.id"), nullable=True)
    designation = db.Column(db.String(200), nullable=False)
    quantite = db.Column(db.Float, nullable=False, default=1)
    prix_unitaire = db.Column(db.Float, nullable=False, default=0)
    total_ligne = db.Column(db.Float, nullable=False, default=0)

    produit = db.relationship("Produit")


class PaiementAbonnement(db.Model):
    """Journal des paiements d'abonnement (traçabilité pour l'admin)."""
    __tablename__ = "paiements_abonnement"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=False)
    palier = db.Column(db.String(20))
    montant = db.Column(db.Float)
    date_paiement = db.Column(db.DateTime, default=now)
    reference_paiement = db.Column(db.String(120), default="")
    valide_par_utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    note = db.Column(db.String(255), default="")

    boutique = db.relationship("Boutique")


class JournalActivite(db.Model):
    """Log d'activité pour audit de sécurité (qui a fait quoi, quand)."""
    __tablename__ = "journal_activite"

    id = db.Column(db.Integer, primary_key=True)
    boutique_id = db.Column(db.Integer, db.ForeignKey("boutiques.id"), nullable=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=True)
    action = db.Column(db.String(255), nullable=False)
    adresse_ip = db.Column(db.String(50), default="")
    date_action = db.Column(db.DateTime, default=now)
