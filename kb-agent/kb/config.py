"""Налаштування бази знань з оточення (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parent.parent

KB_VAULT = Path(os.getenv("KB_VAULT", str(PROJECT_DIR.parent.parent / "kb-vault")))
CHROMA_PATH = Path(os.getenv("CHROMA_PATH", str(PROJECT_DIR / "chroma_data")))
CHROMA_HOST = os.getenv("CHROMA_HOST", "")          # просунуто: режим клієнт-сервер
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
KB_COLLECTION = os.getenv("KB_COLLECTION", "tasky_kb")

EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = int(os.getenv("EMBED_DIM", "768"))

# Обґрунтування - у звіті (розділ «Розбиття на фрагменти»).
CHUNK_CHARS = int(os.getenv("CHUNK_CHARS", "1200"))
TOP_K = int(os.getenv("TOP_K", "4"))
# Косинусна відстань (1 - cos). Обґрунтування - таблиця калібрування eval/retrieval.py.
KB_MAX_DISTANCE = float(os.getenv("KB_MAX_DISTANCE", "0.325"))

# Папки сховища, що не індексуються і не читаються агентом.
EXCLUDED_DIRS = {".obsidian", ".trash", "Templates"}
INBOX_DIR = "Inbox"
