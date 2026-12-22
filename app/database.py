# app/database.py
# Rôle : centraliser la connexion à PostgreSQL pour toute l'application.

import os  # Permet de lire les variables d'environnement du système
from dotenv import load_dotenv  # Charge le contenu du fichier .env
import psycopg  # Pilote Python pour parler à PostgreSQL
from psycopg.rows import dict_row  # Transforme chaque ligne SQL en dictionnaire Python (ex: row["nom"])

# Charge les variables définies dans .env (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)
load_dotenv()


def get_connection():
    """
    Ouvre et retourne une nouvelle connexion vers la base PostgreSQL.
    À utiliser avec un bloc with get_connection() as conn: pour fermer proprement.
    """
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "made_in_cameroun_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        row_factory=dict_row,
    )