import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- RÉPERTOIRES ---
DATA_DIR = os.path.join(BASE_DIR, "documents")
DB_DIR = os.path.join(BASE_DIR, "ma_base_llama")

# --- MODÈLES IA ---
LLM_MODEL = "gemma2:2b"
EMBED_MODEL = "nomic-embed-text"
OLLAMA_URL = "http://localhost:11434"

# --- NOM DE LA COLLECTION ---
COLLECTION_NAME = "cabinet_3c_expertise"