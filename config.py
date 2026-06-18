import os
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": os.getenv("DB_NAME", "cost_master_db"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASS", "admin3c"),
    "port": os.getenv("DB_PORT", "5433")
}

PLAN_COMPTES = {
    "ACHAT_MATIERES": "6011",
    "STOCKS_MP": "3111",
    "STOCKS_EN_COURS": "3511",
    "STOCKS_PF": "3311",
    "FOURNISSEURS": "4011",
    "BANQUE": "5211",
    "CAISSE": "5711",
    "MONNAIE_ELECTRO": "5712",
    "LOYER": "6221",
    "SENELEC": "6051",
    "SALAIRES_ADMIN": "6611",
    "VENTES_PF": "7011",
    "VAR_STOCKS_PF": "7311"
}

HEURES_OUVREES_MOIS = 160
