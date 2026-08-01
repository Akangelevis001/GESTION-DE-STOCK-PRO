"""
Intégration FNE (Facture Normalisée Électronique - DGI Côte d'Ivoire).

IMPORTANT : la structure ci-dessous prépare l'intégration mais N'EST PAS branchée
sur l'API réelle de la DGI, car cela nécessite :
  1. Les identifiants API officiels (obtenus via le portail DGI par le commerçant)
  2. La documentation technique exacte du format de requête DGI
Chaque boutique doit activer FNE dans ses paramètres et fournir ses identifiants.
Sans cela, la soumission est simulée localement (mode "brouillon") pour ne pas
bloquer la facturation normale.
"""
import requests
from flask import current_app


class FneNonConfiguree(Exception):
    pass


def soumettre_facture_fne(boutique, vente):
    """Tente de soumettre une facture à la FNE. Retourne (succes: bool, reference: str, statut: str)."""
    if not boutique.fne_active or not boutique.fne_api_key or not boutique.fne_identifiant_entreprise:
        raise FneNonConfiguree("FNE non configurée pour cette boutique.")

    payload = {
        "identifiant_entreprise": boutique.fne_identifiant_entreprise,
        "numero_facture": vente.numero_document,
        "date": vente.date_vente.isoformat(),
        "montant_ht": vente.montant_ht,
        "montant_tva": vente.montant_tva,
        "montant_ttc": vente.montant_ttc,
        "lignes": [
            {"designation": l.designation, "quantite": l.quantite, "prix_unitaire": l.prix_unitaire}
            for l in vente.lignes
        ],
    }
    headers = {"Authorization": f"Bearer {boutique.fne_api_key}", "Content-Type": "application/json"}
    url = f"{current_app.config['FNE_API_BASE_URL']}/factures"

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        if resp.status_code in (200, 201):
            data = resp.json()
            return True, data.get("reference", ""), "validee"
        return False, "", f"erreur_api_{resp.status_code}"
    except requests.RequestException as e:
        return False, "", f"erreur_connexion: {e}"
