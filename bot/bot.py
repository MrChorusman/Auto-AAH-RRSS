# -*- coding: utf-8 -*-
"""
Bot de Telegram para aprobar publicaciones, siempre encendido (uso en local).
Responde a: /ver, /publicar_x, /publicar_instagram, /publicar_tiktok, /cancelar.
En GitHub Actions no se usa este archivo sino bot/procesar_telegram.py.
No ejecutes los dos a la vez: Telegram solo entrega cada mensaje a uno de ellos.
"""
import asyncio
import sys
from pathlib import Path

# Añadir raíz del proyecto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from bot import acciones
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def _autorizado(update: Update) -> bool:
    return str(update.effective_user.id) == str(TELEGRAM_CHAT_ID)


def _comando(accion):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not _autorizado(update):
            await update.message.reply_text("No autorizado.")
            return
        # Publicar en Instagram/TikTok puede tardar 1-2 min: no bloquear el bot mientras tanto
        await update.message.reply_text(await asyncio.to_thread(accion))

    return handler


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        print("Falta TELEGRAM_BOT_TOKEN en .env")
        return
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("ver", _comando(acciones.ver)))
    for red in ("x", "instagram", "tiktok"):
        app.add_handler(CommandHandler(f"publicar_{red}", _comando(lambda r=red: acciones.publicar(r))))
    app.add_handler(CommandHandler("cancelar", _comando(acciones.cancelar)))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
