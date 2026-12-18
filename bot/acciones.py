# -*- coding: utf-8 -*-
"""
Lógica de los comandos del bot, compartida por:
- bot/bot.py: bot siempre encendido (long polling) para usar en local.
- bot/procesar_telegram.py: ejecución puntual para GitHub Actions.
Cada acción devuelve el texto que hay que responder en Telegram.
"""
from pathlib import Path
from typing import Callable, Dict, Tuple

from src.estado_borrador import cargar_borrador, limpiar_borrador, marcar_publicado
from src.instagram_post import publicar_instagram
from src.tiktok_post import publicar_tiktok
from src.twitter_post import publicar_x

NOMBRES = {"x": "X", "instagram": "Instagram", "tiktok": "TikTok"}
SIN_BORRADOR = "No hay borrador pendiente. Se genera solo los lunes, o con /bandas si faltaban bandas."


def _publicar_x(copy: str, img: Path) -> Tuple[bool, str]:
    ok = publicar_x(copy, img)
    return ok, "" if ok else "revisa los secretos TWITTER_* y que el borrador tenga imagen"


_PUBLICADORES: Dict[str, Callable[[str, Path], Tuple[bool, str]]] = {
    "x": _publicar_x,
    "instagram": publicar_instagram,
    "tiktok": publicar_tiktok,
}


def ver() -> str:
    b = cargar_borrador()
    if not b:
        return SIN_BORRADOR
    hechas = [NOMBRES[r] for r, ok in b.get("publicado", {}).items() if ok and r in NOMBRES]
    return (
        f"Borrador: {b['titulo']}\n"
        f"Bandas: {', '.join(b['bandas'])}\n"
        f"Ya publicado en: {', '.join(hechas) if hechas else 'ninguna red'}\n"
        "Usa /publicar_x, /publicar_instagram o /publicar_tiktok."
    )


def publicar(red: str) -> str:
    b = cargar_borrador()
    if not b:
        return SIN_BORRADOR
    nombre = NOMBRES[red]
    if b.get("publicado", {}).get(red):
        return f"Este borrador ya se publicó en {nombre}. No lo repito."
    copy = b["copies"].get(red, {}).get("copy", "")
    img = b.get("imagen_path")
    ok, msg = _PUBLICADORES[red](copy, Path(img) if img else None)
    if ok:
        marcar_publicado(red)
        return f"✅ Publicado en {nombre}."
    return f"❌ Error al publicar en {nombre}: {msg}"


def cancelar() -> str:
    limpiar_borrador()
    return "Borrador cancelado."
