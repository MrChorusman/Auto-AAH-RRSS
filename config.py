# -*- coding: utf-8 -*-
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()
_LOGO_DEFECTO = BASE_DIR / "aahoras_logo.jpeg"
LOGO_PATH = os.getenv("LOGO_PATH", "").strip() or str(_LOGO_DEFECTO)
if not Path(LOGO_PATH).exists():
    # Rutas antiguas del Mac (p. ej. /Applications/...) no existen en GitHub Actions
    LOGO_PATH = str(_LOGO_DEFECTO)
RSS_URL = os.getenv("RSS_URL") or "https://www.ivoox.com/podcast-a-altas-horas_fg_f166011_filtro_1.xml"
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY", "")
TWITTER_API_SECRET = os.getenv("TWITTER_API_SECRET", "")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN", "")
TWITTER_ACCESS_TOKEN_SECRET = os.getenv("TWITTER_ACCESS_TOKEN_SECRET", "")
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LINK_BIO = os.getenv("LINK_BIO") or "https://t.co/6JkMQXIgit"
LINK_X = os.getenv("LINK_X") or LINK_BIO
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_PAGE_ID = os.getenv("META_PAGE_ID", "")
INSTAGRAM_BUSINESS_ID = os.getenv("INSTAGRAM_BUSINESS_ID", "")
# Para comprobar y renovar el token de Meta (renovar_token_meta.py)
META_APP_ID = os.getenv("META_APP_ID", "")
META_APP_SECRET = os.getenv("META_APP_SECRET", "")
META_GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v25.0")
TIKTOK_ACCESS_TOKEN = os.getenv("TIKTOK_ACCESS_TOKEN", "")
TIKTOK_OPEN_ID = os.getenv("TIKTOK_OPEN_ID", "")

# GitHub Pages: donde se publican las imagenes para Instagram y TikTok (prefijo verificado en TikTok)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "MrChorusman/Auto-AAH-RRSS")
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main")
PAGES_BASE_URL = os.getenv("PAGES_BASE_URL", "https://mrchorusman.github.io/Auto-AAH-RRSS/")

# Carpeta donde guardar borradores y assets para revisión.
# En GitHub Actions apunta a la rama de estado (ver scripts/estado.sh).
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "").strip() or BASE_DIR / "generado").resolve()
