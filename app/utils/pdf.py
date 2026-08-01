import io
import base64
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT, TA_CENTER


def _entete(elements, boutique, styles):
    if boutique.logo_base64:
        try:
            img_data = base64.b64decode(boutique.logo_base64.split(",")[-1])
            img = Image(io.BytesIO(img_data), width=35 * mm, height=25 * mm, kind="proportional")
            elements.append(img)
        except Exception:
            pass

    titre_style = ParagraphStyle("titre_boutique", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#1e293b"))
    elements.append(Paragraph(boutique.nom, titre_style))

    info_style = ParagraphStyle("info", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"))
    lignes_info = []
    if boutique.adresse:
        lignes_info.append(boutique.adresse)
    if boutique.telephone:
        lignes_info.append(f"Tél : {boutique.telephone}")
    if boutique.email_contact:
        lignes_info.append(boutique.email_contact)
    if boutique.rccm:
        lignes_info.append(f"RCCM : {boutique.rccm}")
    for l in lignes_info:
        elements.append(Paragraph(l, info_style))
    elements.append(Spacer(1, 10 * mm))


def generer_pdf_vente(boutique, vente):
    """Génère le PDF d'une facture / devis / reçu de caisse."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm,
                             leftMargin=15 * mm, rightMargin=15 * mm)
    styles = getSampleStyleSheet()
    elements = []

    _entete(elements, boutique, styles)

    libelles = {"facture": "FACTURE", "devis": "DEVIS", "recu_caisse": "REÇU DE CAISSE"}
    titre_doc_style = ParagraphStyle("titre_doc", parent=styles["Heading2"], alignment=TA_RIGHT, textColor=colors.HexColor("#0f766e"))
    elements.append(Paragraph(f"{libelles.get(vente.type_document, 'DOCUMENT')} N° {vente.numero_document}", titre_doc_style))

    date_style = ParagraphStyle("date", parent=styles["Normal"], alignment=TA_RIGHT, fontSize=9)
    elements.append(Paragraph(f"Date : {vente.date_vente.strftime('%d/%m/%Y %H:%M')}", date_style))

    client_nom = vente.client.nom if vente.client else vente.client_nom_libre
    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph(f"<b>Client :</b> {client_nom}", styles["Normal"]))
    if vente.client and vente.client.telephone:
        elements.append(Paragraph(f"Tél : {vente.client.telephone}", styles["Normal"]))
    elements.append(Spacer(1, 8 * mm))

    data = [["Désignation", "Qté", "P.U.", "Total"]]
    for l in vente.lignes:
        data.append([l.designation, f"{l.quantite:g}", f"{l.prix_unitaire:,.0f}".replace(",", " "), f"{l.total_ligne:,.0f}".replace(",", " ")])

    table = Table(data, colWidths=[85 * mm, 20 * mm, 30 * mm, 30 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 6 * mm))

    totaux_data = [["Sous-total HT", f"{vente.montant_ht:,.0f} {boutique.devise}".replace(",", " ")]]
    if vente.taux_tva:
        totaux_data.append([f"TVA ({vente.taux_tva:g}%)", f"{vente.montant_tva:,.0f} {boutique.devise}".replace(",", " ")])
    if vente.remise:
        totaux_data.append(["Remise", f"-{vente.remise:,.0f} {boutique.devise}".replace(",", " ")])
    totaux_data.append(["TOTAL TTC", f"{vente.montant_ttc:,.0f} {boutique.devise}".replace(",", " ")])

    totaux_table = Table(totaux_data, colWidths=[40 * mm, 40 * mm])
    totaux_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#0f766e")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    wrapper = Table([[totaux_table]], colWidths=[165 * mm])
    wrapper.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "RIGHT")]))
    elements.append(wrapper)

    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph(f"Statut : {vente.statut_paiement.upper()} — Mode : {vente.mode_paiement}", styles["Normal"]))
    if vente.fne_soumise:
        elements.append(Paragraph(f"Réf. FNE : {vente.fne_reference or 'en attente'}", styles["Normal"]))

    elements.append(Spacer(1, 12 * mm))
    pied_style = ParagraphStyle("pied", parent=styles["Normal"], alignment=TA_CENTER, fontSize=8, textColor=colors.HexColor("#64748b"))
    elements.append(Paragraph(boutique.pied_de_page_facture or "", pied_style))
    dev_style = ParagraphStyle("dev", parent=styles["Normal"], alignment=TA_CENTER, fontSize=7, textColor=colors.HexColor("#94a3b8"))
    elements.append(Paragraph("Développé par Ange Levis Kouame — 07 09 38 81 81 / 01 40 93 91 70 / 01 02 02 34 78", dev_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer
