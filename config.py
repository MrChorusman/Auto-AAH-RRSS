# -*- coding: utf-8 -*-
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()
LOGO_PATH = os.getenv("LOGO_PATH", str(BASE_DIR / "aahoras_logo.jpeg"))
RSS_URL = os.getenv("RSS_URL", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY", "")
TWITTER_API_SECRET = os.getenv("TWITTER_API_SECRET", "")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN", "")
TWITTER_ACCESS_TOKEN_SECRET = os.getenv("TWITTER_ACCESS_TOKEN_SECRET", "")
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LINK_BIO = os.getenv("LINK_BIO", "https://t.co/6JkMQXIgit")
LINK_X = os.getenv("LINK_X", LINK_BIO)
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_PAGE_ID = os.getenv("META_PAGE_ID", "")
INSTAGRAM_BUSINESS_ID = os.getenv("INSTAGRAM_BUSINESS_ID", "")
TIKTOK_ACCESS_TOKEN = os.getenv("TIKTOK_ACCESS_TOKEN", "")
TIKTOK_OPEN_ID = os.getenv("TIKTOK_OPEN_ID", "")

# Carpeta donde guardar borradores y assets para revisión
OUTPUT_DIR = BASE_DIR / "generado"

# Locución del vídeo vertical (ElevenLabs). Voz por defecto: Marcos (español peninsular)
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "wfwG5A1z7UhZfYQ68gAv")
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_v4")

# Carpeta con las canciones de cada episodio (una subcarpeta por episodio, p. ej. canciones/6x12/)
CANCIONES_DIR = Path(os.getenv("CANCIONES_DIR", str(BASE_DIR / "canciones")))
