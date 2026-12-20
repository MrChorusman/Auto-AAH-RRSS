# -*- coding: utf-8 -*-
"""
Publica una imagen en GitHub Pages (carpeta docs/media del repo) y devuelve su URL publica.

Instagram y TikTok descargan la imagen desde una URL. TikTok (PULL_FROM_URL) solo acepta
URLs de un dominio o prefijo verificado en su portal de desarrolladores; el verificado es
https://mrchorusman.github.io/Auto-AAH-RRSS/ (carpeta docs/ de este repo).

Flujo:
1) Convierte la imagen a JPEG (Instagram y TikTok no aceptan PNG para fotos), max 1080 px.
2) La sube con la API de contenidos de GitHub a docs/media/<fecha>-<hash>.jpg en la rama de Pages.
3) Espera a que GitHub Pages la sirva (suele tardar 30-90 s) y devuelve la URL.

El nombre depende del contenido, asi que si Instagram y TikTok publican la misma imagen,
la segunda llamada la encuentra ya subida y no espera.
"""
import base64
import hashlib
import io
import time
from datetime import date
from pathlib import Path
from typing import Tuple

import requests
from PIL import Image

from config import GITHUB_BRANCH, GITHUB_REPO, GITHUB_TOKEN, PAGES_BASE_URL

CARPETA_MEDIA = "docs/media"
LADO_MAX = 1080
ESPERA_MAX_S = 300
INTERVALO_S = 10


def _a_jpeg(image_path: Path) -> bytes:
    img = Image.open(image_path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        fondo = Image.new("RGB", img.size, (0, 0, 0))
        fondo.paste(img, mask=img.split()[-1])
        img = fondo
    else:
        img = img.convert("RGB")
    img.thumbnail((LADO_MAX, LADO_MAX), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90, optimize=True)
    return buf.getvalue()


def _url_publica(nombre: str) -> str:
    return f"{PAGES_BASE_URL.rstrip('/')}/media/{nombre}"


def _esta_publicada(url: str) -> bool:
    try:
        r = requests.head(url, timeout=15, allow_redirects=False)
        return r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image/")
    except requests.RequestException:
        return False


def _subir_a_github(nombre: str, contenido: bytes) -> Tuple[bool, str]:
    api = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{CARPETA_MEDIA}/{nombre}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    r = requests.get(api, headers=headers, params={"ref": GITHUB_BRANCH}, timeout=20)
    if r.status_code == 200:
        return True, "ya existia en el repo"
    if r.status_code != 404:
        return False, f"GitHub respondio {r.status_code} al comprobar el fichero: {r.text[:200]}"
    r = requests.put(
        api,
        headers=headers,
        json={
            "message": f"media: imagen para redes {nombre}",
            "content": base64.b64encode(contenido).decode("ascii"),
            "branch": GITHUB_BRANCH,
        },
        timeout=60,
    )
    if r.status_code in (200, 201):
        _pedir_build_pages(headers)
        return True, "subida"
    return False, f"GitHub respondio {r.status_code} al subir la imagen: {r.text[:200]}"


def _pedir_build_pages(headers: dict) -> None:
    """
    Pide a GitHub Pages que vuelva a publicar el sitio. Hace falta cuando el commit lo hace el
    GITHUB_TOKEN de Actions, que no siempre dispara el build de Pages. Si falla, no pasa nada:
    lo normal es que el push ya lo haya disparado.
    """
    try:
        requests.post(f"https://api.github.com/repos/{GITHUB_REPO}/pages/builds", headers=headers, timeout=20)
    except requests.RequestException:
        pass


def publicar_imagen(image_path: Path) -> Tuple[bool, str]:
    """Devuelve (True, url) o (False, motivo del error)."""
    if not image_path or not Path(image_path).exists():
        return False, f"No existe la imagen del borrador: {image_path}"
    if not GITHUB_TOKEN:
        return False, "Falta GITHUB_TOKEN en .env (token con permiso de escritura en el repo)"

    try:
        contenido = _a_jpeg(Path(image_path))
    except Exception as e:
        return False, f"No se pudo convertir la imagen a JPEG: {e}"

    huella = hashlib.sha256(contenido).hexdigest()[:12]
    nombre = f"{date.today():%Y%m%d}-{huella}.jpg"
    url = _url_publica(nombre)

    if _esta_publicada(url):
        return True, url

    try:
        ok, detalle = _subir_a_github(nombre, contenido)
    except requests.RequestException as e:
        return False, f"Error de red subiendo a GitHub: {e}"
    if not ok:
        return False, detalle

    limite = time.monotonic() + ESPERA_MAX_S
    while time.monotonic() < limite:
        if _esta_publicada(url):
            return True, url
        time.sleep(INTERVALO_S)
    return False, (
        f"La imagen se subio al repo pero GitHub Pages no la sirve tras {ESPERA_MAX_S} s: {url}. "
        "Comprueba que Pages esta activo sobre la carpeta docs/ y vuelve a intentarlo."
    )
