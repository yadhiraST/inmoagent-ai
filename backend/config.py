
# ============================================================
# INMOAGENT AI
# CONFIGURACIÓN GENERAL DEL SISTEMA
# ============================================================

import os
import json

from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv


# ============================================================
# 1. RUTAS DEL PROYECTO
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = Path(
    os.getenv("DATA_DIR", str(BASE_DIR / "data"))
)

DATA_PROCESADA = DATA_DIR / "data_procesada"

DB_PATH = DATA_DIR / "inmobiliaria.db"

CHROMA_PATH = DATA_DIR / "chroma_db"

# Ruta del modelo de embeddings.
# En local utiliza data/embedding_model.
# En Railway utiliza una ruta independiente del volumen.
EMBEDDING_PATH = Path(
    os.getenv(
        "EMBEDDING_PATH",
        str(DATA_DIR / "embedding_model")
    )
)

RAG_CONFIG_PATH = DATA_DIR / "config_rag.json"

AGENTE_CONFIG_PATH = DATA_DIR / "config_agente_base.json"


# ============================================================
# 2. VARIABLES DE ENTORNO
# ============================================================

load_dotenv(BASE_DIR / ".env", override=True)

APP_NAME = os.getenv("APP_NAME", "InmoAgent AI")

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

APP_HOST = os.getenv("APP_HOST", "127.0.0.1")

APP_PORT = int(
    os.getenv("PORT", os.getenv("APP_PORT", "8000"))
)


# ============================================================
# 3. CONFIGURACIÓN DE GEMINI
# ============================================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

MODELO = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
)

TEMPERATURA = float(
    os.getenv("GEMINI_TEMPERATURE", "0.3")
)


# ============================================================
# 4. CONFIGURACIÓN DEL RAG
# ============================================================

with open(RAG_CONFIG_PATH, "r", encoding="utf-8") as archivo:

    config_rag = json.load(archivo)

COLLECTION_NAME = config_rag["collection_name"]

TOP_K = int(config_rag["top_k"])

EMBEDDING_MODEL = config_rag["modelo"]

CHUNK_SIZE = config_rag["chunk_size"]

CHUNK_OVERLAP = config_rag["chunk_overlap"]


# ============================================================
# 5. CONFIGURACIÓN GEOGRÁFICA
# ============================================================

LIMA = ZoneInfo(
    os.getenv("APP_TIMEZONE", "America/Lima")
)

NOMINATIM_HABILITADO = (
    os.getenv("NOMINATIM_HABILITADO", "False")
    .lower() == "true"
)

NOMINATIM_URL = os.getenv(
    "NOMINATIM_URL",
    "https://nominatim.openstreetmap.org/search"
)

NOMINATIM_USER_AGENT = (
    "InmoAgentAI-URP-academic-demo/1.0"
)


# ============================================================
# 6. CONFIGURACIÓN DE NOTIFICACIONES
# ============================================================

SMTP_HABILITADO = (
    os.getenv("SMTP_HABILITADO", "False")
    .lower() == "true"
)

SMTP_USER = os.getenv("SMTP_USER", "")

SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")


# ============================================================
# 7. CONFIGURACIÓN DE TELEGRAM
# ============================================================

TELEGRAM_BOT_TOKEN = os.getenv(
    "TELEGRAM_BOT_TOKEN",
    ""
)


# ============================================================
# 8. VERIFICACIÓN DE LA CONFIGURACIÓN
# ============================================================

if __name__ == "__main__":

    print("=" * 60)

    print("INMOAGENT AI - CONFIGURACION GENERAL")

    print("=" * 60)

    print("Aplicacion:", APP_NAME)

    print("Version:", APP_VERSION)

    print("Modelo Gemini:", MODELO)

    print("Temperatura:", TEMPERATURA)

    print("Coleccion RAG:", COLLECTION_NAME)

    print("Embedding:", EMBEDDING_MODEL)

    print("Chunk Size:", CHUNK_SIZE)

    print("Chunk Overlap:", CHUNK_OVERLAP)

    print("Top-K:", TOP_K)

    print("Nominatim:", NOMINATIM_HABILITADO)

    print("SMTP:", SMTP_HABILITADO)

    print("\nVERIFICACION DE ARCHIVOS\n")

    print("SQLite:", DB_PATH.is_file())

    print("ChromaDB:", CHROMA_PATH.is_dir())

    print("Embeddings:", EMBEDDING_PATH.is_dir())

    print("Datasets:", DATA_PROCESADA.is_dir())

    print("Configuracion RAG:", RAG_CONFIG_PATH.is_file())

    print("API Key configurada:", bool(GEMINI_API_KEY))

    print("=" * 60)
