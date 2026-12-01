"""Central configuration for ResolveIQ."""
from pathlib import Path
import os

from dotenv import load_dotenv

# Load local development settings from .env when present.
load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", str(DATA_DIR / "chroma")))
if not CHROMA_DIR.is_absolute():
    CHROMA_DIR = BASE_DIR / CHROMA_DIR

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_LLM_MODEL = os.getenv("OLLAMA_LLM_MODEL", "qwen2.5:3b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "resolveiq_incidents")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "12"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))
MAX_RETRIEVAL_DISTANCE = float(
    os.getenv("MAX_RETRIEVAL_DISTANCE", "0.30")
)

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}

MAX_SIMILAR_INCIDENT_DISTANCE = float(
    os.getenv("MAX_SIMILAR_INCIDENT_DISTANCE", "0.25")
)
