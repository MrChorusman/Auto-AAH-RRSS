# -*- coding: utf-8 -*-
"""
Publica en X, Instagram y TikTok lo que se aprueba en el panel (docs/panel).

  python scripts/panel_publicar.py --item ep-20261218-abc123 --redes x,instagram
      publica ya ese item en esas redes (botón "Publicar ahora" del panel)

  python scripts/panel_publicar.py --programados
      publica los items aprobados cuya fecha programada ya ha llegado
      (lo lanza el workflow panel-publicar.yml cada hora; solo estado "programado")

Solo publica redes activas que no estén ya publicadas. El resultado de cada red
(enlace o error) se guarda en contenido.json para que se vea en el panel.
"""
import argparse
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import panel_datos  # noqa: E402


def texto_final(red: Dict[str, Any]) -> str:
    copy = (red.get("copy") or "").strip()
    tags = " ".join(
        t if t.startswith("#") else f"#{t}" for t in (red.get("hashtags") or []) if t and t.strip()
    )
    return f"{copy}\n\n{tags}".strip() if tags else copy


def _publicar(red: str, texto: str, imagen: Optional[Path]) -> Tuple[bool, str]:
    if red == "x":
        from src.twitter_post import publicar_x

        r = publicar_x(texto, imagen)
        if isinstance(r, tuple):
            return bool(r[0]), str(r[1] or "")
        return bool(r), "" if r else "Error al publicar en X (revisa las claves TWITTER_*)"
    if imagen is None:
        return False, f"{red} necesita una imagen"
    if red == "instagram":
        from src.instagram_post import publicar_instagram

        return publicar_instagram(texto, imagen)
    if red == "tiktok":
        from src.tiktok_post import publicar_tiktok

        return publicar_tiktok(texto, imagen)
    return False, f"Red desconocida: {red}"


def _fecha(valor: Optional[str]) -> Optional[datetime]:
    if not valor:
        return None
    try:
        d = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def elegir_trabajo(datos: Dict[str, Any], item_id: Optional[str], redes: Optional[List[str]]) -> List[Tuple[str, str]]:
    """Devuelve [(item_id, red), ...] a publicar."""
    ahora = datetime.now(timezone.utc)
    trabajo = []
    for item in datos.get("items", []):
        if item_id:
            if item.get("id") != item_id:
                continue
        else:
            if item.get("estado") != "programado":
                continue
            cuando = _fecha(item.get("programado_para"))
            if not cuando or cuando > ahora:
                continue
        for nombre, red in (item.get("redes") or {}).items():
            if redes and nombre not in redes:
                continue
            if not red.get("activa", True) or red.get("estado") == "publicado":
                continue
            if not item_id and red.get("estado") == "error":
                continue  # los fallos se reintentan a mano con "Publicar ahora"
            if not (red.get("copy") or "").strip():
                continue
            trabajo.append((item["id"], nombre))
    return trabajo


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--item")
    ap.add_argument("--redes", default="")
    ap.add_argument("--programados", action="store_true")
    args = ap.parse_args()
    if not args.item and not args.programados:
        ap.error("usa --item ID o --programados")

    redes = [r.strip() for r in args.redes.split(",") if r.strip()] or None
    datos, _ = panel_datos.cargar()
    trabajo = elegir_trabajo(datos, args.item, redes)
    if not trabajo:
        print("Nada que publicar.")
        return 0

    items = {i["id"]: i for i in datos.get("items", [])}
    resultados: Dict[Tuple[str, str], Tuple[bool, str]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for item_id, red in trabajo:
            item = items[item_id]
            imagen = None
            ruta = item.get("imagen_principal")
            if ruta:
                imagen = panel_datos.bajar_imagen(ruta, Path(tmp) / item_id)
            ok, motivo = _publicar(red, texto_final(item["redes"][red]), imagen)
            print(f"{item_id} {red}: {'OK' if ok else 'ERROR'} {motivo}")
            resultados[(item_id, red)] = (ok, motivo)

    def aplicar(d: Dict[str, Any]) -> None:
        ahora = panel_datos.ahora_iso()
        for item in d.get("items", []):
            tocado = False
            for (item_id, red), (ok, motivo) in resultados.items():
                if item.get("id") != item_id or red not in item.get("redes", {}):
                    continue
                r = item["redes"][red]
                tocado = True
                if ok:
                    r.update(estado="publicado", publicado_en=ahora, error=None)
                    if motivo.startswith("http"):
                        r["url"] = motivo
                    evento = f"Publicado en {red}"
                else:
                    r.update(estado="error", error=motivo or "Error desconocido")
                    evento = f"Error en {red}: {motivo}"
                item.setdefault("historial", []).append({"fecha": ahora, "evento": evento})
            if not tocado:
                continue
            activas = [r for r in item["redes"].values() if r.get("activa", True)]
            if activas and all(r.get("estado") == "publicado" for r in activas):
                item["estado"] = "publicado"
            elif activas and all(r.get("estado") in ("publicado", "error") for r in activas):
                item["estado"] = "error"
            item["actualizado"] = ahora

    panel_datos.modificar(aplicar, "panel: resultado de publicación")
    return 0 if all(ok for ok, _ in resultados.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
