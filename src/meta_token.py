# -*- coding: utf-8 -*-
"""
Gestion del token de Meta (Instagram Graph API).

- Un token de usuario "largo" caduca a los ~60 dias. Si META_APP_ID y META_APP_SECRET estan en .env,
  este modulo lo renueva solo cuando le quedan menos de DIAS_MARGEN dias.
- Un token de PAGINA obtenido con un token de usuario largo no caduca. `renovar_token_meta.py --pagina`
  lo obtiene y lo guarda: es la opcion recomendada.

El token vigente se guarda en .meta_token.json (fuera de git) y tiene prioridad sobre META_ACCESS_TOKEN.
"""
import json
import time
from pathlib import Path
from typing import Optional, Tuple

import requests

from config import (
    BASE_DIR,
    META_ACCESS_TOKEN,
    META_APP_ID,
    META_APP_SECRET,
    META_GRAPH_VERSION,
    META_PAGE_ID,
)

GRAPH = f"https://graph.facebook.com/{META_GRAPH_VERSION}"
TOKEN_FILE = BASE_DIR / ".meta_token.json"
DIAS_MARGEN = 15


def _guardar(token: str, expira: int, tipo: str) -> None:
    TOKEN_FILE.write_text(
        json.dumps({"access_token": token, "expires_at": expira, "tipo": tipo, "guardado": int(time.time())}, indent=2),
        encoding="utf-8",
    )
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass


def token_actual() -> str:
    if TOKEN_FILE.exists():
        try:
            t = json.loads(TOKEN_FILE.read_text(encoding="utf-8")).get("access_token")
            if t:
                return t
        except (OSError, ValueError):
            pass
    return META_ACCESS_TOKEN


def _tiene_app() -> bool:
    return bool(META_APP_ID and META_APP_SECRET)


def inspeccionar(token: str) -> Tuple[bool, dict]:
    """debug_token: devuelve (ok, data) con is_valid, expires_at (0 = no caduca), type, scopes."""
    if not _tiene_app():
        return False, {"message": "Faltan META_APP_ID y META_APP_SECRET para inspeccionar el token"}
    r = requests.get(
        f"{GRAPH}/debug_token",
        params={"input_token": token, "access_token": f"{META_APP_ID}|{META_APP_SECRET}"},
        timeout=20,
    )
    d = r.json()
    if "data" in d:
        return True, d["data"]
    return False, d.get("error", {"message": f"HTTP {r.status_code}"})


def intercambiar_largo(token: str) -> Tuple[bool, str, int]:
    """Cambia un token de usuario (corto o largo) por uno largo nuevo (~60 dias)."""
    r = requests.get(
        f"{GRAPH}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": META_APP_ID,
            "client_secret": META_APP_SECRET,
            "fb_exchange_token": token,
        },
        timeout=20,
    )
    d = r.json()
    nuevo = d.get("access_token")
    if not nuevo:
        return False, d.get("error", {}).get("message", f"HTTP {r.status_code}"), 0
    expira = int(time.time()) + int(d.get("expires_in", 0)) if d.get("expires_in") else 0
    return True, nuevo, expira


def obtener_token_pagina(token_usuario_largo: str) -> Tuple[bool, str]:
    """Token de pagina: no caduca si se pide con un token de usuario largo."""
    if not META_PAGE_ID:
        return False, "Falta META_PAGE_ID en .env"
    r = requests.get(
        f"{GRAPH}/{META_PAGE_ID}",
        params={"fields": "access_token", "access_token": token_usuario_largo},
        timeout=20,
    )
    d = r.json()
    if d.get("access_token"):
        return True, d["access_token"]
    return False, d.get("error", {}).get("message", f"HTTP {r.status_code}")


def asegurar_token() -> Tuple[Optional[str], str]:
    """
    Devuelve (token, aviso). Renueva el token si caduca pronto y hay credenciales de app.
    token es None si no hay token utilizable.
    """
    token = token_actual()
    if not token:
        return None, "Falta META_ACCESS_TOKEN en .env"
    if not _tiene_app():
        return token, ""
    try:
        ok, info = inspeccionar(token)
        if not ok:
            return token, f"No se pudo comprobar el token de Meta: {info.get('message')}"
        if not info.get("is_valid"):
            msg = info.get("error", {}).get("message", "token invalido o caducado")
            return None, f"El token de Meta no es valido ({msg}). Genera uno nuevo y ejecuta renovar_token_meta.py"
        expira = int(info.get("expires_at") or 0)
        if expira == 0:
            return token, ""
        if expira - time.time() > DIAS_MARGEN * 86400:
            return token, ""
        if info.get("type") != "USER":
            return token, "El token de Meta caduca pronto y no es de usuario: genera uno nuevo."
        ok, nuevo, nueva_exp = intercambiar_largo(token)
        if not ok:
            return token, f"El token de Meta caduca pronto y no se pudo renovar: {nuevo}"
        _guardar(nuevo, nueva_exp, "USER")
        return nuevo, "Token de Meta renovado automaticamente."
    except requests.RequestException as e:
        return token, f"Error de red comprobando el token de Meta: {e}"
