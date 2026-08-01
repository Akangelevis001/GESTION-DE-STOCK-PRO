from functools import wraps
from flask import redirect, url_for, flash, abort
from flask_login import current_user


def super_admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_super_admin():
            abort(403)
        return f(*args, **kwargs)
    return wrapper


def commercant_or_caissier_required(f):
    """Bloque le super-admin sur les routes boutique, et refuse l'accès si le
    compte boutique est verrouillé (essai expiré / abonnement expiré / suspendu)."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.is_super_admin():
            abort(403)
        boutique = current_user.boutique
        if boutique is None:
            abort(403)
        if not boutique.compte_accessible():
            flash("Votre accès est verrouillé. Veuillez régulariser votre abonnement.", "warning")
            return redirect(url_for("subscription.verrouille"))
        return f(*args, **kwargs)
    return wrapper


def commercant_only(f):
    """Comme ci-dessus, mais réservé au rôle 'commercant' (pas les caissiers) —
    pour les paramètres sensibles de la boutique."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "commercant":
            abort(403)
        if not current_user.boutique or not current_user.boutique.compte_accessible():
            flash("Votre accès est verrouillé. Veuillez régulariser votre abonnement.", "warning")
            return redirect(url_for("subscription.verrouille"))
        return f(*args, **kwargs)
    return wrapper
