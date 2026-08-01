from app.models import db, Utilisateur


def seed_super_admin():
    existe = Utilisateur.query.filter_by(role="super_admin").first()
    if existe:
        return
    admin = Utilisateur(
        nom_utilisateur="Admin",
        email="",
        role="super_admin",
        boutique_id=None,
        actif=True,
    )
    admin.set_password("Admin123")
    db.session.add(admin)
    db.session.commit()
