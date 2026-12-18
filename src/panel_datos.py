# -*- coding: utf-8 -*-
"""
Datos del panel de contenidos (docs/panel).

El panel guarda todo en la rama PANEL_RAMA (por defecto "panel-datos") del repo:
  contenido.json          lista de publicaciones, borradores e ideas
  media/<id>/<archivo>    imágenes de cada publicación

Este módulo lee y escribe esa rama con la API de GitHub. Necesita:
  GITHUB_TOKEN       token con permiso de escritura en el repo (en Actions ya existe)
  GITHUB_REPOSITORY  "usuario/repo" (en Actions ya existe; en local ponlo en .env)
Sin token trabaja en local, en generado/panel/, para poder probar sin GitHub.
"""
import base64
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import OUTPUT_DIR

API = "https://api.github.com"
ARCHIVO = "contenido.json"
REDES = ("x", "instagram", "tiktok")


def _cfg() -> Tuple[str, str, str]:
    return (
        os.getenv("GITHUB_TOKEN", "").strip(),
        os.getenv("GITHUB_REPOSITORY", "MrChorusman/Auto-AAH-RRSS").strip(),
        os.getenv("PANEL_RAMA", "panel-datos").strip(),
    )


def ahora_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def datos_vacios() -> Dict[str, Any]:
    return {"version": 1, "actualizado": ahora_iso(), "items": []}


def _local_dir() -> Path:
    return OUTPUT_DIR / "panel"


def _headers(token: str) -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


# ---------------------------------------------------------------- rama y ficheros

def _asegurar_rama(token: str, repo: str, rama: str) -> None:
    """Crea la rama de datos desde la rama por defecto si no existe."""
    h = _headers(token)
    r = requests.get(f"{API}/repos/{repo}/git/ref/heads/{rama}", headers=h, timeout=30)
    if r.status_code == 200:
        return
    info = requests.get(f"{API}/repos/{repo}", headers=h, timeout=30).json()
    base = info.get("default_branch", "main")
    sha = requests.get(f"{API}/repos/{repo}/git/ref/heads/{base}", headers=h, timeout=30).json()["object"]["sha"]
    r = requests.post(
        f"{API}/repos/{repo}/git/refs",
        headers=h,
        json={"ref": f"refs/heads/{rama}", "sha": sha},
        timeout=30,
    )
    if r.status_code not in (201, 422):  # 422: la creó otro a la vez
        r.raise_for_status()


def _leer_fichero(ruta: str) -> Tuple[Optional[bytes], Optional[str]]:
    token, repo, rama = _cfg()
    if not token:
        p = _local_dir() / ruta
        return (p.read_bytes() if p.exists() else None), None
    r = requests.get(
        f"{API}/repos/{repo}/contents/{ruta}",
        headers=_headers(token),
        params={"ref": rama},
        timeout=30,
    )
    if r.status_code == 404:
        return None, None
    r.raise_for_status()
    j = r.json()
    if j.get("content"):
        return base64.b64decode(j["content"]), j["sha"]
    # Ficheros > 1 MB: la API no trae el contenido, se baja por download_url
    raw = requests.get(j["download_url"], headers=_headers(token), timeout=60)
    raw.raise_for_status()
    return raw.content, j["sha"]


def _escribir_fichero(ruta: str, contenido: bytes, mensaje: str, sha: Optional[str]) -> str:
    """Escribe un fichero en la rama de datos. Devuelve el nuevo sha (vacío en local)."""
    token, repo, rama = _cfg()
    if not token:
        p = _local_dir() / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contenido)
        return ""
    _asegurar_rama(token, repo, rama)
    body = {
        "message": mensaje,
        "content": base64.b64encode(contenido).decode("ascii"),
        "branch": rama,
    }
    if sha:
        body["sha"] = sha
    r = requests.put(f"{API}/repos/{repo}/contents/{ruta}", headers=_headers(token), json=body, timeout=60)
    r.raise_for_status()
    return r.json()["content"]["sha"]


# ---------------------------------------------------------------- API pública

def cargar() -> Tuple[Dict[str, Any], Optional[str]]:
    """Devuelve (datos, sha). Si aún no hay datos, devuelve una estructura vacía."""
    contenido, sha = _leer_fichero(ARCHIVO)
    if not contenido:
        return datos_vacios(), None
    return json.loads(contenido.decode("utf-8")), sha


def guardar(datos: Dict[str, Any], sha: Optional[str], mensaje: str) -> str:
    datos["actualizado"] = ahora_iso()
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    return _escribir_fichero(ARCHIVO, texto.encode("utf-8"), mensaje, sha)


def modificar(funcion, mensaje: str, intentos: int = 3) -> Dict[str, Any]:
    """
    Carga los datos, aplica funcion(datos) y guarda. Si alguien (el panel) guardó
    entre medias, GitHub responde 409 y se reintenta con los datos nuevos.
    """
    ultimo_error: Optional[Exception] = None
    for _ in range(intentos):
        datos, sha = cargar()
        funcion(datos)
        try:
            guardar(datos, sha, mensaje)
            return datos
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code in (409, 422):
                ultimo_error = e
                continue
            raise
    raise RuntimeError(f"No se pudo guardar {ARCHIVO}: {ultimo_error}")


def subir_imagen(item_id: str, ruta_local: Path) -> str:
    """Sube una imagen a media/<id>/ y devuelve su ruta dentro de la rama."""
    ruta_local = Path(ruta_local)
    nombre = re.sub(r"[^A-Za-z0-9._-]", "_", ruta_local.name)
    destino = f"media/{item_id}/{nombre}"
    _, sha = _leer_fichero(destino)
    _escribir_fichero(destino, ruta_local.read_bytes(), f"panel: imagen {destino}", sha)
    return destino


def bajar_imagen(ruta: str, carpeta: Path) -> Optional[Path]:
    contenido, _ = _leer_fichero(ruta)
    if not contenido:
        return None
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / Path(ruta).name
    destino.write_bytes(contenido)
    return destino


def nuevo_id(prefijo: str = "item") -> str:
    return f"{prefijo}-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6]}"


def _longitud_x(texto: str) -> int:
    # X cuenta cada enlace como 23 caracteres
    return len(re.sub(r"https?://\S+", "x" * 23, texto))


def _recortar_hashtags_x(copy: str, hashtags: List[str], maximo: int = 280) -> List[str]:
    """Quita hashtags del final hasta que copy + hashtags quepa en un post de X."""
    tags = list(hashtags)
    while tags and _longitud_x(f"{copy}\n\n{' '.join(tags)}") > maximo:
        tags.pop()
    return tags


def item_episodio(
    guid: str,
    titulo: str,
    bandas: List[str],
    copies: Dict[str, Dict[str, Any]],
    enlace: str = "",
    fecha: str = "",
) -> Dict[str, Any]:
    ahora = ahora_iso()
    copies = {red: dict(copies.get(red) or {}) for red in REDES}
    copies["x"]["hashtags"] = _recortar_hashtags_x(copies["x"].get("copy", ""), copies["x"].get("hashtags", []))
    return {
        "id": nuevo_id("ep"),
        "tipo": "episodio",
        "estado": "borrador",
        "titulo": titulo,
        "episodio": {"guid": guid, "titulo": titulo, "bandas": bandas, "enlace": enlace, "fecha": fecha},
        "redes": {
            red: {
                "activa": True,
                "copy": (copies.get(red) or {}).get("copy", ""),
                "hashtags": list((copies.get(red) or {}).get("hashtags", [])),
                "estado": "pendiente",
                "publicado_en": None,
                "url": None,
                "error": None,
            }
            for red in REDES
        },
        "imagenes": [],
        "imagen_principal": None,
        "programado_para": None,
        "notas": "",
        "creado": ahora,
        "actualizado": ahora,
        "historial": [{"fecha": ahora, "evento": "Generado automáticamente desde el RSS"}],
    }


def registrar_episodio(
    guid: str,
    titulo: str,
    bandas: List[str],
    copies: Dict[str, Dict[str, Any]],
    imagenes: List[str],
    enlace: str = "",
    fecha: str = "",
) -> str:
    """
    Añade el borrador del episodio al panel (o lo sustituye si ese episodio ya
    estaba y no se ha publicado nada). Devuelve el id del item.
    """
    item = item_episodio(guid, titulo, bandas, copies, enlace, fecha)
    rutas = []
    for p in imagenes:
        if p and Path(p).exists():
            rutas.append(subir_imagen(item["id"], Path(p)))
    item["imagenes"] = rutas
    item["imagen_principal"] = rutas[0] if rutas else None

    def aplicar(datos: Dict[str, Any]) -> None:
        items = datos.setdefault("items", [])
        for i, existente in enumerate(items):
            if existente.get("tipo") == "episodio" and (existente.get("episodio") or {}).get("guid") == guid:
                publicado = any(
                    (r or {}).get("estado") == "publicado" for r in (existente.get("redes") or {}).values()
                )
                if publicado:
                    return  # no pisar algo que ya salió
                items[i] = item
                return
        items.insert(0, item)

    modificar(aplicar, f"panel: borrador del episodio {titulo[:60]}")
    return item["id"]
