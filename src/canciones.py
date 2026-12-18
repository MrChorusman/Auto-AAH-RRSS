# -*- coding: utf-8 -*-
"""
Canciones del episodio desde una carpeta local, para los fragmentos del vídeo vertical.

Estructura (la carpeta NO se sube a GitHub: está en .gitignore):

    canciones/
      6x12/
        Temples - Jet Stream Heart.mp3
        Tigercub - Fall In Fall Out.m4a
        ...

- Una subcarpeta por episodio, con el número tal y como sale en el título (6x12).
  Si no existe, se usa canciones/ directamente.
- El nombre del archivo debe contener el nombre de la banda; da igual el formato
  (mp3, m4a, wav, flac, aiff, ogg).
- Ruta configurable con CANCIONES_DIR en .env (por ejemplo una carpeta de iCloud o Drive).
"""
import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from config import CANCIONES_DIR

EXTENSIONES = {".mp3", ".m4a", ".wav", ".flac", ".aiff", ".aif", ".ogg", ".aac"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def buscar_canciones(
    pistas: Sequence[Tuple[str, str]], num_episodio: str = "", base: Optional[Path] = None
) -> List[Optional[Path]]:
    """Devuelve, para cada (banda, canción), el archivo de audio que le corresponde o None."""
    base = Path(base or CANCIONES_DIR)
    carpeta = base / num_episodio if num_episodio and (base / num_episodio).is_dir() else base
    if not carpeta.is_dir():
        return [None] * len(pistas)
    archivos = [p for p in sorted(carpeta.iterdir()) if p.suffix.lower() in EXTENSIONES]
    usados = set()
    res: List[Optional[Path]] = []
    for banda, cancion in pistas:
        nb, nc = _norm(banda), _norm(cancion or "")
        candidatos = [a for a in archivos if a not in usados and nb and nb in _norm(a.stem)]
        # Si la banda aparece en varios archivos, desempata por la canción
        mejor = next((a for a in candidatos if nc and nc in _norm(a.stem)), None) or (
            candidatos[0] if candidatos else None
        )
        if mejor:
            usados.add(mejor)
        res.append(mejor)
    return res
