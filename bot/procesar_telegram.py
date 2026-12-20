# -*- coding: utf-8 -*-
"""
Procesa de una vez los mensajes pendientes del bot de Telegram y termina.

Pensado para GitHub Actions (.github/workflows/telegram-aprobar.yml), que lo lanza
cada pocos minutos: así no hace falta un servidor con el bot siempre encendido.
Telegram guarda los mensajes no leídos 24 h, así que nada se pierde entre ejecuciones.

Comandos: /ver, /publicar_x, /publicar_instagram, /publicar_tiktok, /cancelar,
/bandas Banda 1, Banda 2 (genera el borrador de un episodio sin bandas).
"""
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

from bot import acciones
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


def _get_updates(offset: Optional[int] = None) -> List[dict]:
    params = {"timeout": 0, "allowed_updates": '["message"]'}
    if offset is not None:
        params["offset"] = offset
    r = requests.get(f"{API}/getUpdates", params=params, timeout=30)
    data = r.json()
    if not data.get("ok"):
        # 409 = hay un webhook o un bot.py encendido leyendo los mismos mensajes
        raise RuntimeError(f"getUpdates falló: {data.get('description')}")
    return data["result"]


def _responder(chat_id: int, texto: str) -> None:
    requests.post(f"{API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=15)


def _bandas(args: str) -> str:
    if not args.strip():
        return "Uso: /bandas Banda 1, Banda 2, Banda 3"
    import main as flujo  # importación tardía: solo hace falta para este comando

    flujo.main(bandas_manual=args)
    return "Hecho. Si el episodio estaba pendiente, te acabo de mandar el borrador."


def ejecutar(texto: str) -> Optional[str]:
    """Devuelve la respuesta a un mensaje, o None si no es un comando conocido."""
    texto = texto.strip()
    if not texto.startswith("/"):
        return None
    comando, _, args = texto.partition(" ")
    comando = comando.split("@", 1)[0].lower()  # /ver@MiBot -> /ver
    if comando == "/ver":
        return acciones.ver()
    if comando.startswith("/publicar_") and comando[len("/publicar_"):] in acciones.NOMBRES:
        return acciones.publicar(comando[len("/publicar_"):])
    if comando == "/cancelar":
        return acciones.cancelar()
    if comando == "/bandas":
        return _bandas(args)
    if comando in ("/start", "/ayuda", "/help"):
        return ("Comandos: /ver, /publicar_x, /publicar_instagram, /publicar_tiktok, "
                "/cancelar, /bandas Banda 1, Banda 2")
    return None


def main() -> int:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Faltan TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID")
        return 1
    updates = _get_updates()
    if not updates:
        print("Sin mensajes nuevos.")
        return 0
    # Confirmar a Telegram ANTES de actuar: si algo falla a mitad, preferimos no
    # repetir una publicación a publicar dos veces.
    _get_updates(offset=updates[-1]["update_id"] + 1)

    for u in updates:
        msg = u.get("message") or {}
        texto = msg.get("text") or ""
        chat_id = (msg.get("chat") or {}).get("id")
        autor = (msg.get("from") or {}).get("id")
        if not texto or chat_id is None:
            continue
        if str(autor) != str(TELEGRAM_CHAT_ID):
            if texto.startswith("/"):
                _responder(chat_id, "No autorizado.")
            continue
        try:
            respuesta = ejecutar(texto)
        except Exception as e:  # que un fallo no deje sin respuesta al resto
            respuesta = f"❌ Error procesando {texto.split()[0]}: {e}"
        if respuesta:
            print(f"{texto.split()[0]} -> {respuesta.splitlines()[0]}")
            _responder(chat_id, respuesta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
