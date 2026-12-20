# -*- coding: utf-8 -*-
"""
Comprueba y renueva el token de Meta para Instagram.

  python renovar_token_meta.py              # muestra estado y renueva si caduca pronto
  python renovar_token_meta.py --pagina     # guarda un token de PAGINA que no caduca (recomendado)
  python renovar_token_meta.py --token XXX  # parte de un token nuevo (p. ej. copiado del Graph API Explorer)

Necesita META_APP_ID y META_APP_SECRET en .env. El resultado se guarda en .meta_token.json.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src import meta_token as mt  # noqa: E402


def _fecha(ts: int) -> str:
    return "nunca" if not ts else datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--pagina", action="store_true", help="obtener token de pagina que no caduca")
    p.add_argument("--token", help="token de partida (si no, el actual)")
    a = p.parse_args()

    if not (mt.META_APP_ID and mt.META_APP_SECRET):
        print("Faltan META_APP_ID y META_APP_SECRET en .env")
        return 1

    token = a.token or mt.token_actual()
    if not token:
        print("No hay token: pasa uno con --token o rellena META_ACCESS_TOKEN")
        return 1

    ok, info = mt.inspeccionar(token)
    if not ok or not info.get("is_valid"):
        print(f"Token no valido: {info.get('message') or info.get('error')}")
        return 1
    print(f"Token actual: tipo={info.get('type')} caduca={_fecha(int(info.get('expires_at') or 0))}")

    if info.get("type") == "USER":
        ok, largo, exp = mt.intercambiar_largo(token)
        if not ok:
            print(f"No se pudo obtener token largo: {largo}")
            return 1
        if a.pagina:
            ok, pag = mt.obtener_token_pagina(largo)
            if not ok:
                print(f"No se pudo obtener token de pagina: {pag}")
                return 1
            _, info_p = mt.inspeccionar(pag)
            mt._guardar(pag, int(info_p.get("expires_at") or 0), "PAGE")
            print(f"Guardado token de PAGINA. Caduca: {_fecha(int(info_p.get('expires_at') or 0))}")
        else:
            mt._guardar(largo, exp, "USER")
            print(f"Guardado token de usuario largo. Caduca: {_fecha(exp)}")
    elif a.token:
        mt._guardar(token, int(info.get("expires_at") or 0), info.get("type", ""))
        print("Guardado el token indicado.")
    else:
        print("El token no es de usuario; no hay nada que renovar.")
    print(f"Fichero: {mt.TOKEN_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
