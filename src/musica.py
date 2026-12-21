# -*- coding: utf-8 -*-
"""
Fragmentos de las canciones del episodio para el vídeo vertical.

Usa la preescucha de 30 s de iTunes (la misma búsqueda que da las portadas del
collage). La licencia del programa cubre el uso de fragmentos en redes.
"""
from pathlib import Path
from typing import Optional

import requests


def descargar_preescucha(banda: str, cancion: str, destino: Path) -> Optional[Path]:
    """Descarga la preescucha de iTunes de banda+canción. Devuelve la ruta o None."""
    termino = f"{banda} {cancion}".strip()
    if not termino:
        return None
    try:
        r = requests.get(
            "https://itunes.apple.com/search",
            params={"term": termino, "media": "music", "entity": "song", "limit": 1},
            headers={"User-Agent": "AutoAAHRRSS/1.0"},
            timeout=8,
        )
        resultados = r.json().get("results", []) if r.status_code == 200 else []
        url = resultados[0].get("previewUrl") if resultados else None
        if not url:
            return None
        audio = requests.get(url, timeout=15)
        if audio.status_code != 200:
            return None
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(audio.content)
        return destino
    except Exception:
        return None
