# -*- coding: utf-8 -*-
"""
Guarda y carga el borrador actual pendiente de aprobación (para Telegram bot y publicación).

Las rutas de imagen se guardan relativas a OUTPUT_DIR para que el borrador funcione
igual en el Mac que en GitHub Actions (donde la carpeta cambia entre ejecuciones).
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import OUTPUT_DIR


BORRADOR_FILE = OUTPUT_DIR / "borrador_actual.json"


def _a_relativa(ruta: str) -> str:
    p = Path(ruta)
    try:
        return str(p.resolve().relative_to(OUTPUT_DIR))
    except ValueError:
        return str(p)


def _a_absoluta(ruta: Optional[str]) -> Optional[str]:
    if not ruta:
        return ruta
    p = Path(ruta)
    if p.is_absolute() and p.exists():
        return str(p)
    # Relativa a OUTPUT_DIR (o absoluta antigua de otra máquina: usar solo el nombre)
    for candidata in (OUTPUT_DIR / p, OUTPUT_DIR / p.name):
        if candidata.exists():
            return str(candidata)
    return str(OUTPUT_DIR / p)


def guardar_borrador(
    guid: str,
    titulo: str,
    bandas: List[str],
    copies: Dict[str, Dict[str, Any]],
    imagen_path: str,
    imagenes_extra: Optional[List[str]] = None,
    video_path: Optional[str] = None,
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "guid": guid,
        "titulo": titulo,
        "bandas": bandas,
        "copies": copies,
        "imagen_path": _a_relativa(imagen_path),
        "imagenes_extra": [_a_relativa(p) for p in (imagenes_extra or [])],
        "video_path": _a_relativa(video_path) if video_path else None,
        "publicado": {},
    }
    _escribir(data)


def _escribir(data: Dict[str, Any]) -> None:
    with open(BORRADOR_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def cargar_borrador() -> Optional[Dict[str, Any]]:
    if not BORRADOR_FILE.exists():
        return None
    with open(BORRADOR_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["imagen_path"] = _a_absoluta(data.get("imagen_path"))
    data["imagenes_extra"] = [_a_absoluta(p) for p in data.get("imagenes_extra", [])]
    data["video_path"] = _a_absoluta(data.get("video_path"))
    data.setdefault("publicado", {})
    return data


def marcar_publicado(red: str) -> None:
    """Anota que el borrador ya se publicó en una red, para no publicarlo dos veces."""
    if not BORRADOR_FILE.exists():
        return
    with open(BORRADOR_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("publicado", {})[red] = True
    _escribir(data)


def limpiar_borrador() -> None:
    if BORRADOR_FILE.exists():
        BORRADOR_FILE.unlink()
