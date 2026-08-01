# Guide de déploiement — GestionPro

## 1. Test en local (avant tout déploiement)

```
python -m venv venv
venv\Scripts\activate        (Windows)   /   source venv/bin/activate   (Mac/Linux)
pip install -r requirements.txt
python run.py
```
Ouvrez http://127.0.0.1:5000 — connexion admin par défaut : **Admin / Admin123**
(changez ce mot de passe immédiatement depuis "Mon profil" une fois connecté).

Sous Windows, double-cliquez simplement sur **LANCER.bat**.

En local, la base de données est un fichier SQLite (`app/saas.db`), aucune configuration requise.

## 2. Déploiement en ligne sur Render (recommandé)

1. Créez un compte sur https://render.com et un dépôt GitHub avec ce code.
2. Sur Render : **New > PostgreSQL** → créez une base, copiez son "Internal Database URL".
3. Sur Render : **New > Web Service** → connectez votre dépôt GitHub.
   - **Build Command** : `pip install -r requirements.txt -r requirements-postgres.txt`
   - **Start Command** : `gunicorn run:app`
     ⚠️ Render propose parfois automatiquement `gunicorn app:app` — c'est FAUX pour ce
     projet (notre dossier s'appelle `app` mais le point d'entrée est `run.py`).
     Si votre déploiement échoue avec une erreur `AppImportError: Failed to find
     attribute 'app' in 'app'`, allez dans **Settings > Start Command**, remplacez
     par `gunicorn run:app`, sauvegardez, puis relancez un déploiement manuel
     ("Manual Deploy > Deploy latest commit").
4. Dans **Environment**, ajoutez ces variables :
   - `SECRET_KEY` → générez une longue chaîne aléatoire (ex: `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `DATABASE_URL` → collez l'URL PostgreSQL de l'étape 2
   - `FLASK_ENV` → `production`
5. Déployez. Render fournit automatiquement HTTPS.
6. Connectez-vous avec Admin/Admin123 et **changez immédiatement le mot de passe admin**.

## 3. Installation sur téléphone (PWA)

Une fois le site en ligne (HTTPS actif) :
- **Android (Chrome)** : menu ⋮ → "Ajouter à l'écran d'accueil" / "Installer l'application"
- **iPhone (Safari)** : bouton Partager → "Sur l'écran d'accueil"

L'application s'installe comme une app native, avec icône et sans barre d'adresse.

## 4. Sécurité — checklist avant mise en production

- [ ] Changer le mot de passe admin par défaut
- [ ] Définir un `SECRET_KEY` unique et long (jamais celui du fichier .env.example)
- [ ] Vérifier que `FLASK_ENV=production` est bien défini (active les cookies sécurisés HTTPS-only)
- [ ] Sauvegardes régulières de la base PostgreSQL (Render propose des snapshots automatiques payants — à activer)
- [ ] Ne jamais commiter le fichier `.env` réel dans Git

## 5. Intégration FNE (DGI Côte d'Ivoire)

La structure est prête (`app/utils/fne.py`), mais elle nécessite pour chaque
boutique :
- Un identifiant entreprise DGI
- Une clé API DGI

Ces identifiants sont saisis par chaque commerçant dans **Paramètres > Intégration FNE**.
Le format exact de l'API DGI n'étant pas documenté publiquement de façon stable,
`app/utils/fne.py` est le seul fichier à ajuster une fois la documentation
officielle DGI obtenue (structure de requête déjà posée, il suffira d'ajuster
l'URL et le format du payload).

## 6. Notifications SMS/WhatsApp (rapports quotidiens)

Non branché par défaut — nécessite un compte chez un fournisseur (ex: Twilio,
ou l'API WhatsApp Business officielle). Les numéros sont déjà collectés dans
les paramètres boutique, prêts à être utilisés dès qu'un fournisseur est choisi.

## 7. Structure du projet

```
saas/
├── run.py                  # point d'entrée
├── config.py                # configuration (paliers, essai, etc.)
├── requirements.txt
├── Procfile                 # pour Render/Heroku
├── LANCER.bat                # démarrage local Windows
├── app/
│   ├── __init__.py          # app factory + sécurité
│   ├── models.py             # toutes les tables (multi-tenant)
│   ├── routes/                # auth, admin, shop, pos, stock, invoices, settings, api, subscription
│   ├── utils/                  # décorateurs, pdf, fne, numérotation
│   ├── templates/
│   └── static/                  # manifest PWA, service worker, icônes
```
