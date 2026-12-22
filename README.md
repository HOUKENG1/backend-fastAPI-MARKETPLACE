# API Made in Cameroun — Backend (Sprint 1)

API REST développée avec FastAPI et PostgreSQL pour la gestion des terroirs, des produits locaux, des labels de conformité et des commandes groupées.

## Prérequis

- Python 3.10+
- PostgreSQL avec la base de données made_in_cameroun_db créée et peuplée (via seed.sql)
- VS Code avec l'extension REST Client (optionnel, pour exécuter requests.http)

## Structure du projet

```text
backend-FastAPI/
├── app/
│   ├── database.py      # Connexion PostgreSQL (psycopg + dict_row)
│   └── main.py          # Application FastAPI et les 5 endpoints REST
├── .env                 # Variables d'environnement locales (non versionné)
├── .env.example         # Exemple de configuration sans mot de passe
├── .gitignore           # Fichiers/dossiers ignorés par Git
├── requirements.txt     # Dépendances Python du projet
├── requests.http        # Requêtes de test REST Client
└── README.md            # Documentation du projet

```

Installation et configuration

- Cloner le projet et ouvrir le dossier :
  cd D:\backend-FastAPI

- Créer et activer l'environnement virtuel :
  python -m venv venv
  .\venv\Scripts\Activate.ps1

  (Si PowerShell bloque l'exécution du script : Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)

- Installer les dépendances :
  pip install -r requirements.txt

  (Ou manuellement : pip install fastapi uvicorn pydantic "psycopg[binary]" python-dotenv)

- Configurer la connexion à PostgreSQL :
  Crée un fichier .env à la racine (à partir de .env.example) :
  DB_HOST=localhost
  DB_PORT=5432
  DB_NAME=made_in_cameroun_db
  DB_USER=postgres
  DB_PASSWORD=mon_mot_de_passe_postgres

Lancer le serveur
Avec l'environnement (venv) actif :
uvicorn app.main:app --reload

- URL de l'API : http://127.0.0.1:8000
- Documentation interactive (Swagger UI) : http://127.0.0.1:8000/docs
  Endpoints disponibles (Sprint 1)
  | Méthode | Endpoint | Description |
  |---|---|---|
  | GET | /terroirs | Lister les terroirs (filtres optionnels : region_id, q) |
  | GET | /produits | Rechercher les produits actifs (region_id, terroir_id, categorie_id, filiere, prix_max, q) |
  | POST | /produits/{produit_id}/labels | Associer ou mettre à jour un label de conformité sur un produit |
  | POST | /commandes-groupees | Créer une nouvelle commande groupée |
  | POST | /commandes-groupees/{commande_id}/items | Ajouter une participation et recalculer le poids cumulé et la part transport |
  Teste de l'API
- Via REST Client : ouvre requests.http dans VS Code et clique sur Send Request au-dessus de chaque requête.
- Via Swagger : ouvre http://127.0.0.1:8000/docs dans ton navigateur pour tester directement les routes et visualiser les schémas JSON.
