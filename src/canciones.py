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


def carpeta_episodio(num_episodio: str = "", base: Optional[Path] = None) -> Optional[Path]:
    """Carpeta del episodio: canciones/15x08, canciones/AAH - 15x08… (vale cualquier nombre que lleve el número)."""
    base = Path(base or CANCIONES_DIR)
    if not base.is_dir():
        return None
    if num_episodio:
        if (base / num_episodio).is_dir():
            return base / num_episodio
        patron = re.compile(r"(?<![0-9])" + re.escape(num_episodio.lower()) + r"(?![0-9])")
        for d in sorted(base.iterdir()):
            if d.is_dir() and patron.search(d.name.lower()):
                return d
    return base


def _audios(carpeta: Path) -> List[Path]:
    return [p for p in sorted(carpeta.iterdir()) if p.is_file() and p.suffix.lower() in EXTENSIONES]


def _es_sintonia(p: Path) -> bool:
    n = _norm(p.stem)
    return "intro" in n or "sintonia" in n


# "02b..Dani 2 T - BOKKA - Neverland.mp3"  ->  orden, presentador, banda, canción
_PATRON = re.compile(
    r"^\s*(?P<orden>\d+)\w*\.+\s*(?P<quien>.+?)\s+(?:\d+|bonus)\s*t\s+-\s+(?P<banda>.+?)\s+-\s+(?P<cancion>.+?)\s*$",
    re.IGNORECASE,
)


def leer_carpeta(num_episodio: str = "", base: Optional[Path] = None) -> List[dict]:
    """
    Lee la carpeta del episodio con el formato del programa:
    «NN..Presentador N T - Banda - Canción.mp3» (o simplemente «Banda - Canción.mp3»).
    Devuelve [{"banda", "cancion", "presentador", "archivo"}] en orden; la sintonía no cuenta.
    """
    carpeta = carpeta_episodio(num_episodio, base)
    if carpeta is None:
        return []
    res = []
    for a in _audios(carpeta):
        if _es_sintonia(a):
            continue
        nombre = unicodedata.normalize("NFC", a.stem)
        m = _PATRON.match(nombre)
        if m:
            banda, cancion, quien = m["banda"], m["cancion"], m["quien"].strip()
        elif " - " in nombre:
            banda, cancion, quien = *nombre.split(" - ", 1), ""
        else:
            continue
        banda = re.sub(r"\s+", " ", banda).strip()
        res.append({"banda": banda, "cancion": cancion.strip(), "presentador": quien, "archivo": a})
    return res


def buscar_sintonia(num_episodio: str = "", base: Optional[Path] = None) -> Optional[Path]:
    """La sintonía del programa (un archivo con «INTRO» o «sintonía» en el nombre), si está."""
    carpeta = carpeta_episodio(num_episodio, base)
    if carpeta is None:
        return None
    for d in (carpeta, Path(base or CANCIONES_DIR)):
        for a in _audios(d) if d.is_dir() else []:
            if _es_sintonia(a):
                return a
    return None


def buscar_canciones(
    pistas: Sequence[Tuple[str, str]], num_episodio: str = "", base: Optional[Path] = None
) -> List[Optional[Path]]:
    """Devuelve, para cada (banda, canción), el archivo de audio que le corresponde o None."""
    carpeta = carpeta_episodio(num_episodio, base)
    if carpeta is None:
        return [None] * len(pistas)
    archivos = [p for p in _audios(carpeta) if not _es_sintonia(p)]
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
