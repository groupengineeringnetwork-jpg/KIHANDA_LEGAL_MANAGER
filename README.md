# KIHANDA & ASSOCIÉS – LEGAL MANAGER

MVP de gestion de cabinet d'avocats avec Flask et PostgreSQL.

## Fonctionnalités
- Tableau de bord
- Clients et dossiers judiciaires
- Audiences / rendez-vous
- Archives numériques (PDF, images, Word, Excel, TXT ; 16 Mo)
- Journal de caisse (CDF et USD)
- Comptes utilisateurs et rôles
- Espace client sécurisé

## Lancement local (Windows)
1. Installer Python 3.12.
2. Décompresser le ZIP et ouvrir le dossier `KIHANDA_LEGAL_MANAGER` dans VS Code.
3. Ouvrir le terminal dans ce dossier.
4. Exécuter :

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

5. Définir les variables d'environnement avant de lancer l'application :

PowerShell :
```powershell
$env:SECRET_KEY="une-cle-secrete-longue-et-aleatoire"
$env:ADMIN_EMAIL="admin@votrecabinet.cd"
$env:ADMIN_PASSWORD="UnMotDePasseTresSolide!"
python app.py
```

6. Ouvrir http://127.0.0.1:5000

La première exécution crée automatiquement les tables et le compte administrateur. Si `ADMIN_PASSWORD` n'est pas défini en local, le mot de passe initial est `ChangeMe-2026!` : changez-le immédiatement dans Mon profil.

## Déploiement Render
1. Créer un dépôt GitHub privé nommé `KIHANDA_LEGAL_MANAGER`.
2. Envoyer tous les fichiers du ZIP à la racine du dépôt (app.py et requirements.txt doivent être à la racine).
3. Sur Render, choisir **New +** puis **Blueprint** et connecter le dépôt GitHub.
4. Render détecte `render.yaml` et propose de créer le service web et la base PostgreSQL.
5. Au moment de la configuration, saisir une valeur forte pour `ADMIN_PASSWORD`. Render génère `SECRET_KEY` et relie `DATABASE_URL`.
6. Cliquer sur Apply et attendre le statut **Live**.
7. Ouvrir l'URL Render et se connecter avec l'e-mail `ADMIN_EMAIL` et le mot de passe `ADMIN_PASSWORD`.
8. Créer les quatre autres comptes dans **Utilisateurs & accès**.

## Rôles
- Administrateur : accès à tous les modules et création des comptes internes.
- Avocat : clients, dossiers, audiences et documents.
- Secrétariat : clients, dossiers, audiences et documents.
- Comptabilité : comptabilité et caisse.
- Client : portail personnel.

Pour créer un compte Client : créez d'abord sa fiche dans Clients, puis dans Utilisateurs choisissez le rôle Client et associez le compte à cette fiche. Le client ne verra que les dossiers et documents associés à sa fiche.

## Points importants avant une utilisation réelle
- Ce projet est un MVP de départ. Faites-le valider par le cabinet avant d'y importer des dossiers réels.
- Configurez une sauvegarde PostgreSQL régulière.
- Le stockage local Render des fichiers téléversés n'est pas durable sans disque persistant ou stockage objet externe. Pour les archives réelles, connecter un stockage persistant chiffré.
- Renforcer les journaux d'audit, la protection CSRF, la politique de conservation, les sauvegardes et les tests de sécurité avant production.
- Ne partagez jamais le mot de passe administrateur.
- Les documents et données juridiques sont confidentiels : limiter strictement les accès et respecter les obligations applicables en RDC.
