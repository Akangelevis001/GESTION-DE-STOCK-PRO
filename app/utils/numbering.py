from datetime import datetime
from app.models import Vente

PREFIXES = {"facture": "FAC", "devis": "DEV", "recu_caisse": "REC"}


def prochain_numero(boutique_id, type_document):
    prefixe = PREFIXES.get(type_document, "DOC")
    annee = datetime.utcnow().strftime("%Y")
    compte = Vente.query.filter_by(boutique_id=boutique_id, type_document=type_document).count()
    return f"{prefixe}-{annee}-{compte + 1:05d}"
