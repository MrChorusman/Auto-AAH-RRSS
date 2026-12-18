# -*- coding: utf-8 -*-
"""
Genera el texto (copy) y hashtags para cada red.
Tono: cercano, irónico; "el indie que más nos gusta", "una hora de buena música", "Los benditos tarados".
Siempre en español. Enlace en bio donde aplique.

Cada copy nombra las bandas del episodio y las etiqueta con su @ en esa red, segun cuentas_bandas.json.
Las bandas sin usuario conocido se escriben con su nombre, sin etiquetar.
"""
import json
import re
from typing import Dict, List, Optional

import requests

from config import BASE_DIR, GROQ_API_KEY, LINK_BIO, LINK_X

CUENTAS_FILE = BASE_DIR / "cuentas_bandas.json"
LIMITES = {"x": 280, "instagram": 2200, "tiktok": 2200}


def cargar_cuentas() -> Dict[str, Dict[str, str]]:
    """{nombre_banda_en_minusculas: {"x": usuario, "instagram": usuario, "tiktok": usuario}}"""
    try:
        datos = json.loads(CUENTAS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k.strip().lower(): v for k, v in datos.items() if not k.startswith("_") and isinstance(v, dict)}


def mencion(banda: str, red: str, cuentas: Optional[Dict[str, Dict[str, str]]] = None) -> str:
    """'@usuario' si conocemos la cuenta de la banda en esa red; si no, el nombre tal cual."""
    cuentas = cargar_cuentas() if cuentas is None else cuentas
    usuario = (cuentas.get(banda.strip().lower()) or {}).get(red, "").strip().lstrip("@")
    return f"@{usuario}" if usuario else banda


def bandas_sin_cuenta(bandas: List[str], cuentas: Optional[Dict[str, Dict[str, str]]] = None) -> Dict[str, List[str]]:
    """Por red, las bandas que se publicaran sin etiquetar (para avisar en el borrador)."""
    cuentas = cargar_cuentas() if cuentas is None else cuentas
    return {
        red: [b for b in bandas if not (cuentas.get(b.strip().lower()) or {}).get(red)]
        for red in ("x", "instagram", "tiktok")
    }


def _linea_bandas(bandas: List[str], red: str, cuentas: Dict[str, Dict[str, str]]) -> str:
    if not bandas:
        return ""
    return "Suenan: " + ", ".join(mencion(b, red, cuentas) for b in bandas)


def _componer(cuerpo: str, bandas: List[str], red: str, cuentas: Dict[str, Dict[str, str]], cierre: str = "") -> str:
    """
    cuerpo + linea de bandas + cierre (enlace o "Enlace en bio"), respetando el limite de la red.
    En X, si no caben todas las bandas, se ponen las que quepan y "y mas".
    """
    limite = LIMITES.get(red, 2200)
    partes_fin = f"\n{cierre}" if cierre else ""
    for n in range(len(bandas), -1, -1):
        linea = _linea_bandas(bandas[:n], red, cuentas)
        if linea and n < len(bandas):
            linea += " y más"
        texto = cuerpo + (f"\n\n{linea}" if linea else "") + partes_fin
        if len(texto) <= limite:
            return texto
    return (cuerpo[: max(0, limite - len(partes_fin) - 3)] + "...") + partes_fin


def copy_plantilla(
    titulo: str,
    bandas: List[str],
    red: str,
    cuentas: Optional[Dict[str, Dict[str, str]]] = None,
) -> str:
    """Copy de plantilla: titulo + CTA + bandas etiquetadas. Sin juicios ni valoraciones."""
    cuentas = cargar_cuentas() if cuentas is None else cuentas
    frases_cta = [
        "Una hora de buena música.",
        "El indie que más nos gusta.",
        "Nuevo episodio listo para escuchar 🎧",
    ]
    idx = hash(titulo) % len(frases_cta)
    cta = frases_cta[idx]

    if red == "x":
        return _componer(f"🕐 {titulo}\n\n{cta}", bandas, red, cuentas, LINK_X)
    if red == "instagram":
        return _componer(f"Nuevo episodio: {titulo}\n\n{cta}", bandas, red, cuentas, "Enlace en bio.")
    if red == "tiktok":
        return _componer(f"🕐 {titulo}\n\n{cta}", bandas, red, cuentas, "Enlace en bio.")
    return f"{titulo}\n\n{cta}\n\n{LINK_BIO}"


def sugerir_hashtags(titulo: str, bandas: List[str], red: str) -> List[str]:
    """
    Hashtags orientados a viralidad: indie, música, podcast, nombres de bandas.
    """
    base = ["#indie", "#podcast", "#musica", "#AAltasHoras", "#LosBenditosTarados"]
    if bandas:
        for b in bandas[:7]:
            tag = "#" + re.sub(r"[^\wáéíóúñ]", "", b.replace(" ", ""))[:20]
            if tag != "#" and tag not in base:
                base.append(tag)
    if red == "instagram":
        base.extend(["#indiespanish", "#nuevomusic", "#goodmusic"])
    if red == "tiktok":
        base.extend(["#indie", "#music", "#fyp", "#podcast"])
    return base[:15]


def copy_con_ia(
    titulo: str,
    bandas: List[str],
    red: str,
    cuentas: Optional[Dict[str, Dict[str, str]]] = None,
) -> Optional[str]:
    """
    La IA escribe solo la entradilla (titulo + llamada a escuchar). La linea con las bandas
    etiquetadas se añade despues, para que los @ sean exactos y no inventados.
    """
    if not GROQ_API_KEY:
        return None
    cuentas = cargar_cuentas() if cuentas is None else cuentas
    instrucciones = {
        "x": "Para X: MÁXIMO 140 caracteres.",
        "instagram": "Para Instagram: MÁXIMO 250 caracteres.",
        "tiktok": "Para TikTok: MÁXIMO 150 caracteres.",
    }
    prompt = (
        "Eres el community manager del podcast 'A Altas Horas'. "
        "Escribe UNA entradilla breve para anunciar el episodio. "
        "REGLAS ESTRICTAS: NO hagas juicios ni valoraciones. NO pongas enlaces, arrobas ni hashtags "
        "(la lista de bandas con sus @ se añade aparte, después de tu texto). "
        "Solo: título del episodio + llamada a la acción para escuchar. "
        "Frases permitidas: 'una hora de buena música', 'el indie que más nos gusta'. "
        f"Título: {titulo}. "
        f"Bandas del episodio (solo como contexto, puedes nombrar alguna sin @): {', '.join(bandas[:10])}. "
        f"{instrucciones.get(red, '')} "
        "En español. Sin comillas."
    )
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 120,
            },
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json()
            text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            text = re.sub(r"https?://\S+|[@#]\w+", "", text).strip().strip('"\'')
            text = re.sub(r"[ \t]{2,}", " ", re.sub(r"\s+([,.!?])", r"\1", text)).strip()
            if text:
                if red == "x":
                    return _componer(text[:180], bandas, red, cuentas, LINK_X)
                return _componer(text[:400], bandas, red, cuentas, "Enlace en bio.")
    except Exception:
        pass
    return None


def generar_copy_y_hashtags(
    titulo: str,
    bandas: List[str],
    usar_ia: bool = True,
) -> dict:
    """
    Devuelve {"x": {"copy": "...", "hashtags": []}, "instagram": ..., "tiktok": ...}
    Cada copy nombra las bandas y las etiqueta con su @ en esa red (cuentas_bandas.json).
    "sin_cuenta" lista las bandas que van sin etiquetar en esa red.
    """
    cuentas = cargar_cuentas()
    faltan = bandas_sin_cuenta(bandas, cuentas)
    resultado = {}
    for red in ("x", "instagram", "tiktok"):
        copy = copy_con_ia(titulo, bandas, red, cuentas) if usar_ia else None
        if not copy:
            copy = copy_plantilla(titulo, bandas, red, cuentas)
        resultado[red] = {
            "copy": copy,
            "hashtags": sugerir_hashtags(titulo, bandas, red),
            "sin_cuenta": faltan[red],
        }
    return resultado
