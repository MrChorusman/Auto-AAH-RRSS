# -*- coding: utf-8 -*-
"""
Locución del vídeo vertical con ElevenLabs (texto a voz con marcas de tiempo).

Devuelve el audio y el instante en que se dice cada palabra, para que el vídeo
pueda sincronizar el tracklist y los fragmentos de canciones con la voz.

Configuración (.env):
- ELEVENLABS_API_KEY   clave de la API
- ELEVENLABS_VOICE_ID  voz (por defecto Marcos, español peninsular: wfwG5A1z7UhZfYQ68gAv)
- ELEVENLABS_MODEL     modelo (por defecto eleven_v4)
"""
import base64
import os
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import requests

from config import ELEVENLABS_API_KEY, ELEVENLABS_MODEL, ELEVENLABS_VOICE_ID

# Cómo se escribe el nombre del programa para que la voz lo diga de corrido («Aaltas Horas»,
# sin separar la «A»). Cambiable con NOMBRE_HABLADO en .env.
NOMBRE_HABLADO = os.getenv("NOMBRE_HABLADO", "Aaltas Horas")

Palabra = Dict[str, object]  # {"text": str, "start": float, "end": float}


def nombre_hablado(banda: str) -> str:
    """Cómo se dice la banda: sin colaboraciones («BOKKA ft. SMOLIK» -> «Bokka») y sin mayúsculas que se deletreen."""
    b = re.split(r"\s+(?:ft\.?|feat\.?|featuring|with|con)\s+", banda.strip(), maxsplit=1, flags=re.IGNORECASE)[0]
    b = b.strip().rstrip(".")
    return " ".join(w.capitalize() if len(w) > 3 and w.isupper() else w for w in b.split())


def guion_locucion(titulo_episodio: str, bandas: Sequence[str], num_episodio: str = "") -> str:
    """Texto que lee la voz: saludo, las bandas una a una y la llamada a la bio."""
    nombres = [nombre_hablado(b) for b in bandas if b and b.strip()][:7]
    # Una frase corta por banda, con el nombre al final: el vídeo corta justo tras
    # el nombre y mete la canción, así cada corte cae en una pausa natural.
    entradas = ["Abrimos con", "Seguimos con", "Ojo a", "Suena", "Llega", "No falta"]
    frases = []
    for i, nombre in enumerate(nombres):
        if i == len(nombres) - 1 and len(nombres) > 1:
            frases.append(f"Y cerramos con {nombre}.")
        else:
            frases.append(f"{entradas[i % len(entradas)]} {nombre}.")
    lista = " ".join(frases)
    episodio = ""
    if num_episodio and "x" in num_episodio:
        temporada, numero = num_episodio.split("x", 1)
        temporada, numero = temporada.lstrip("0") or "0", numero.lstrip("0") or "0"
        episodio = f" Episodio {temporada} por {numero}, ya disponible."
    tag = "[excited] " if ELEVENLABS_MODEL.startswith(("eleven_v3", "eleven_v4")) else ""
    return f"{tag}¡Buenas noches, gente! Esto es lo que suena esta semana en {NOMBRE_HABLADO}. {lista}{episodio} ¡Escúchalo en el enlace de la bio!"


def generar_locucion(texto: str, destino: Path) -> Tuple[Path, List[Palabra]]:
    """Llama a ElevenLabs y guarda el MP3. Devuelve (ruta, palabras con tiempos)."""
    if not ELEVENLABS_API_KEY:
        raise RuntimeError("Falta ELEVENLABS_API_KEY en .env")
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}/with-timestamps",
        headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
        params={"output_format": "mp3_44100_128"},
        json={"text": texto, "model_id": ELEVENLABS_MODEL},
        timeout=120,
    )
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs respondió {r.status_code}: {r.text[:300]}")
    data = r.json()
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(base64.b64decode(data["audio_base64"]))
    alin = data.get("alignment") or data.get("normalized_alignment") or {}
    return destino, palabras_desde_alineacion(
        alin.get("characters", []),
        alin.get("character_start_times_seconds", []),
        alin.get("character_end_times_seconds", []),
    )


def palabras_desde_alineacion(chars, inicios, finales) -> List[Palabra]:
    """Agrupa la alineación por caracteres de ElevenLabs en palabras con tiempos."""
    palabras: List[Palabra] = []
    actual, t0, t1 = "", None, None
    for c, a, b in zip(chars, inicios, finales):
        if c.isspace():
            if actual:
                palabras.append({"text": actual, "start": t0, "end": t1})
            actual, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        actual += c
        t1 = b
    if actual:
        palabras.append({"text": actual, "start": t0, "end": t1})
    # Quita marcas de dirección tipo [excited]
    return [p for p in palabras if not re.fullmatch(r"\[[^\]]*\]", str(p["text"]))]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def localizar_bandas(palabras: Sequence[Palabra], bandas: Sequence[str]) -> List[Optional[Tuple[float, float]]]:
    """
    Para cada banda devuelve (inicio, fin) del momento en que la voz la nombra, o None.
    Busca en orden, para no confundir una banda con otra que se nombre antes.
    """
    tokens = [_norm(str(p["text"])) for p in palabras]
    pos = 0
    res: List[Optional[Tuple[float, float]]] = []
    for banda in bandas:
        objetivo = _norm(nombre_hablado(banda))
        encontrado = None
        for i in range(pos, len(tokens)):
            acumulado = ""
            for j in range(i, min(i + 8, len(tokens))):
                acumulado += tokens[j]
                if acumulado == objetivo:
                    encontrado = (i, j)
                    break
                if not objetivo.startswith(acumulado):
                    break
            if encontrado:
                break
        if encontrado:
            i, j = encontrado
            res.append((float(palabras[i]["start"]), float(palabras[j]["end"])))
            pos = j + 1
        else:
            res.append(None)
    return res
