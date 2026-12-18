# -*- coding: utf-8 -*-
"""
Vídeo corto vertical (9:16, 1080x1920) para TikTok y Reels, estilo "cinta de casete".

Animación (10 s por defecto):
- 0.0-0.8 s  el casete entra desde arriba; las bobinas giran todo el vídeo y la
             cinta pasa de la bobina izquierda a la derecha.
- 0.7-1.7 s  el título del episodio se "escribe" a rotulador en la etiqueta.
- 1.6 s ...  el tracklist aparece línea a línea; un ▶ marca la canción que "suena".
- al final   "enlace en la bio ▶" a mano, y fundido a negro el último medio segundo.

Todo queda por encima del ~20 % inferior de la pantalla, que tapan los textos de
TikTok y Reels.

Pillow dibuja cada fotograma y ffmpeg lo codifica a MP4 H.264 + AAC. ffmpeg llega con
`imageio-ffmpeg` (pip) o se usa el del sistema (brew install ffmpeg).
Tipografías (licencia OFL) en fonts/: Space Mono y Permanent Marker.
"""
import math
import random
import re
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFont

ANCHO, ALTO = 1080, 1920

PAPEL = (233, 224, 204)
CARCASA = (40, 40, 44)
CARCASA_OSC = (55, 55, 60)
ETIQUETA = (245, 240, 225)
ROJO = (214, 62, 52)
AZUL_BOLI = (30, 40, 110)
TINTA = (30, 30, 30)
GRIS = (110, 100, 90)
CINTA = (78, 52, 38)

_FONTS = Path(__file__).resolve().parent.parent / "fonts"


def _font(nombre: str, size: int):
    archivos = {
        "mono": "SpaceMono-Regular.ttf",
        "monob": "SpaceMono-Bold.ttf",
        "marker": "PermanentMarker-Regular.ttf",
    }
    for candidato in (_FONTS / archivos[nombre], _FONTS / "BebasNeue-Regular.ttf"):
        try:
            return ImageFont.truetype(str(candidato), size)
        except OSError:
            continue
    return ImageFont.load_default()


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
    raise RuntimeError(
        "No se encontró ffmpeg. Instala 'imageio-ffmpeg' (pip install -r requirements.txt) "
        "o ffmpeg en el sistema (brew install ffmpeg)."
    )


def _ancho(font, texto: str) -> int:
    bbox = font.getbbox(texto)
    return bbox[2] - bbox[0]


def _recortar(texto: str, font, max_w: int) -> str:
    if _ancho(font, texto) <= max_w:
        return texto
    while texto and _ancho(font, texto + "…") > max_w:
        texto = texto[:-1]
    return texto.rstrip() + "…"


def _wrap(texto: str, font, max_w: int, max_lineas: int) -> List[str]:
    lineas, actual = [], []
    for palabra in texto.split():
        prueba = " ".join(actual + [palabra])
        if _ancho(font, prueba) <= max_w or not actual:
            actual.append(palabra)
        else:
            lineas.append(" ".join(actual))
            actual = [palabra]
    if actual:
        lineas.append(" ".join(actual))
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        ultima = lineas[-1].split()
        while len(ultima) > 1 and _ancho(font, " ".join(ultima) + "…") > max_w:
            ultima.pop()
        lineas[-1] = " ".join(ultima).rstrip(",;:") + "…"
    elif len(lineas) == 2:
        # Reparte las palabras para que las dos líneas queden equilibradas
        palabras = texto.split()
        cortes = [
            (" ".join(palabras[:k]), " ".join(palabras[k:])) for k in range(1, len(palabras))
        ]
        validos = [c for c in cortes if _ancho(font, c[0]) <= max_w and _ancho(font, c[1]) <= max_w]
        if validos:
            lineas = list(min(validos, key=lambda c: max(_ancho(font, c[0]), _ancho(font, c[1]))))
    return [_recortar(l, font, max_w) for l in lineas]


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c = 1.4
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def _prog(t: float, inicio: float, dur: float) -> float:
    return max(0.0, min(1.0, (t - inicio) / dur))


def _separar_titulo(titulo: str) -> Tuple[str, str]:
    """'A Altas Horas 6x12 - Temples, Tigercub y más' -> ('6x12', 'Temples, Tigercub y más')."""
    m = re.search(r"\b(\d{1,2}\s*[xX]\s*\d{1,3})\b", titulo)
    num = m.group(1).replace(" ", "").lower() if m else ""
    resto = titulo
    if " - " in titulo:
        resto = titulo.split(" - ", 1)[1]
    elif m:
        resto = titulo[m.end():]
    resto = re.sub(r"^(a\s+altas\s+horas)\b", "", resto.strip(" -–—:·"), flags=re.IGNORECASE)
    resto = resto.strip(" -–—:·") or titulo
    return num, resto


def _grano(size, intensidad: int = 22) -> Image.Image:
    ruido = Image.effect_noise(size, intensidad).convert("L").point(lambda v: 128 + (v - 128) // 2)
    return Image.merge("RGB", (ruido, ruido, ruido))


# Geometría del casete
CX0, CY0, CX1, CY1 = 90, 120, 990, 700
LAB = (CX0 + 40, CY0 + 40, CX1 - 40, CY1 - 150)  # etiqueta
VENTANA = (300, CY0 + 262, 780, CY0 + 412)
BOBINAS = (400, 680)
BOB_Y = (VENTANA[1] + VENTANA[3]) // 2
R_MIN, R_MAX = 34, 74
TRACK_Y0 = 790
TRACK_PASO = 84
ZONA_SEGURA = 1536  # por debajo, TikTok/Reels ponen sus textos y botones


def _dibujar_casete_base(num: str) -> Image.Image:
    """Casete sin bobinas ni texto animado, sobre fondo transparente."""
    cas = Image.new("RGBA", (ANCHO, CY1 + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(cas)
    d.rounded_rectangle([CX0 + 10, CY0 + 16, CX1 + 10, CY1 + 16], 40, fill=(0, 0, 0, 70))  # sombra
    d.rounded_rectangle([CX0, CY0, CX1, CY1], 40, fill=CARCASA)
    for sx, sy in ((CX0 + 30, CY0 + 30), (CX1 - 30, CY0 + 30), (CX0 + 30, CY1 - 30), (CX1 - 30, CY1 - 30)):
        d.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=CARCASA_OSC)
        d.line([sx - 6, sy, sx + 6, sy], fill=(25, 25, 28), width=3)
    d.rounded_rectangle(LAB, 20, fill=ETIQUETA)
    d.rectangle([LAB[0], LAB[1], LAB[2], LAB[1] + 70], fill=ROJO)
    cabecera = "A ALTAS HORAS  ·  CARA A" + (f"  ·  {num}" if num else "")
    d.text((LAB[0] + 30, LAB[1] + 12), cabecera, font=_font("monob", 36), fill=(255, 255, 255))
    for k in range(3):  # renglones de la etiqueta
        y = LAB[1] + 120 + k * 46
        d.line([LAB[0] + 30, y + 40, LAB[2] - 30, y + 40], fill=(220, 212, 195), width=2)
    d.rounded_rectangle(VENTANA, 26, fill=(28, 26, 26), outline=(15, 15, 15), width=4)
    d.polygon(
        [(CX0 + 200, CY1), (CX0 + 250, CY1 - 110), (CX1 - 250, CY1 - 110), (CX1 - 200, CY1)], fill=CARCASA_OSC
    )
    for hx in (CX0 + 300, CX1 - 300, ANCHO // 2):
        d.ellipse([hx - 14, CY1 - 62, hx + 14, CY1 - 34], fill=(25, 25, 28))
    return cas


def _dibujar_bobinas(capa: Image.Image, avance: float, angulo: float) -> None:
    d = ImageDraw.Draw(capa)
    radios = (R_MAX - (R_MAX - R_MIN) * avance, R_MIN + (R_MAX - R_MIN) * avance)
    d.rectangle([BOBINAS[0], BOB_Y + 40, BOBINAS[1], BOB_Y + 46], fill=CINTA)  # cinta entre bobinas
    for cx, r in zip(BOBINAS, radios):
        d.ellipse([cx - r, BOB_Y - r, cx + r, BOB_Y + r], fill=CINTA)
        d.ellipse([cx - 30, BOB_Y - 30, cx + 30, BOB_Y + 30], fill=ETIQUETA)
        d.ellipse([cx - 13, BOB_Y - 13, cx + 13, BOB_Y + 13], fill=(60, 60, 64))
        for k in range(6):
            a = angulo + k * math.pi / 3
            px, py = cx + 21 * math.cos(a), BOB_Y + 21 * math.sin(a)
            d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(60, 60, 64))


def generar_video_vertical(
    bandas_y_canciones: Sequence[Tuple[str, str]],
    titulo_episodio: str,
    output_dir: Path,
    prefijo: str = "aah",
    duracion: float = 10.0,
    fps: int = 30,
    audio_path: Optional[Path] = None,
) -> Path:
    """
    Crea el MP4 vertical "cinta de casete" con el tracklist del episodio.
    bandas_y_canciones: [(banda, canción), ...] (la canción puede ir vacía); se muestran hasta 7.
    Si se pasa audio_path se usa como pista de audio; si no, lleva una pista en silencio.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pistas = [(b.strip(), (c or "").strip()) for b, c in bandas_y_canciones if b and b.strip()][:7]
    if not pistas:
        raise ValueError("Se necesita al menos una banda para el tracklist")

    num, texto_titulo = _separar_titulo(titulo_episodio)
    random.seed(titulo_episodio)

    # --- Capas estáticas ---
    fondo = ImageChops.overlay(Image.new("RGB", (ANCHO, ALTO), PAPEL), _grano((ANCHO, ALTO)))
    casete = _dibujar_casete_base(num)

    f_titulo = _font("marker", 44)
    lineas_titulo = _wrap(texto_titulo, f_titulo, LAB[2] - LAB[0] - 60, 2)
    capa_titulo = Image.new("RGBA", (LAB[2] - LAB[0], 110), (0, 0, 0, 0))
    dt = ImageDraw.Draw(capa_titulo)
    for k, linea in enumerate(lineas_titulo):
        dt.text((30, k * 50), linea, font=f_titulo, fill=AZUL_BOLI)

    f_banda, f_cancion, f_num = _font("monob", 38), _font("mono", 28), _font("monob", 38)
    max_w = ANCHO - 200 - 110
    capas_pista = []
    for n, (banda, cancion) in enumerate(pistas, 1):
        capa = Image.new("RGBA", (ANCHO, TRACK_PASO), (0, 0, 0, 0))
        dp = ImageDraw.Draw(capa)
        dp.text((110, 0), f"{n:02d}", font=f_num, fill=ROJO)
        dp.text((200, 0), _recortar(banda, f_banda, max_w), font=f_banda, fill=TINTA)
        if cancion:
            dp.text((200, 46), _recortar(cancion, f_cancion, max_w), font=f_cancion, fill=GRIS)
        capas_pista.append(capa)

    cabecera_tl = Image.new("RGBA", (ANCHO, 70), (0, 0, 0, 0))
    ImageDraw.Draw(cabecera_tl).text((110, 0), "TRACKLIST", font=_font("monob", 46), fill=ROJO)

    # Con pocas canciones, se centra todo verticalmente en la zona segura
    alto_contenido = TRACK_Y0 + 80 + len(pistas) * TRACK_PASO + 20 + 70
    off = max(0, (ZONA_SEGURA - alto_contenido) // 2)
    track_y0 = TRACK_Y0 + off
    y_cta = track_y0 + 80 + len(pistas) * TRACK_PASO + 20
    # La flecha se dibuja aparte: el ▶ no está en Permanent Marker
    capa_cta = Image.new("RGBA", (ANCHO, 90), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa_cta)
    texto_cta = "enlace en la bio"
    f_cta = _font("marker", 54)
    dc.text((110, 0), texto_cta, font=f_cta, fill=AZUL_BOLI)
    tx = 110 + _ancho(f_cta, texto_cta) + 30
    dc.polygon([(tx, 22), (tx, 62), (tx + 34, 42)], fill=ROJO)

    # --- Tiempos ---
    t_titulo = (0.7, 1.0)
    t_tracklist = 1.6
    paso_pista = min(0.45, (duracion * 0.45) / max(1, len(pistas)))
    t_fin_lista = t_tracklist + 0.3 + paso_pista * len(pistas)
    t_cta = min(t_fin_lista + 0.3, duracion - 2.5)

    salida = output_dir / f"{prefijo}_video_vertical.mp4"
    cmd = [
        _ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}", "-r", str(fps), "-i", "-",
    ]
    if audio_path and Path(audio_path).exists():
        cmd += ["-i", str(audio_path)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    cmd += [
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k",
        "-af", f"afade=t=out:st={max(0.0, duracion - 1):.2f}:d=1",
        "-t", f"{duracion:.2f}",
        str(salida),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    negro = Image.new("RGB", (ANCHO, ALTO), (0, 0, 0))
    try:
        for i in range(int(round(duracion * fps))):
            t = i / fps
            frame = fondo.copy()

            # Casete: entra desde arriba con un pequeño rebote
            dy = off + int(-(CY1 + 60 + off) * (1 - _ease_out_back(_prog(t, 0.0, 0.8))))
            cas = casete.copy()
            _dibujar_bobinas(cas, avance=t / duracion, angulo=t * 2 * math.pi * 0.9)
            # Título a rotulador: se revela de izquierda a derecha, línea a línea
            p_tit = _prog(t, *t_titulo)
            if p_tit > 0:
                n_l = len(lineas_titulo)
                for k in range(n_l):
                    pk = max(0.0, min(1.0, p_tit * n_l - k))
                    if pk <= 0:
                        continue
                    ancho_vis = int((LAB[2] - LAB[0]) * pk)
                    trozo = capa_titulo.crop((0, k * 50, ancho_vis, k * 50 + 60))
                    cas.paste(trozo, (LAB[0], LAB[1] + 98 + k * 46), trozo)
            frame.paste(cas, (0, dy), cas)

            # Tracklist
            p_cab = _ease_out(_prog(t, t_tracklist, 0.3))
            if p_cab > 0:
                frame.paste(cabecera_tl, (int(-40 * (1 - p_cab)), track_y0), _alpha(cabecera_tl, p_cab))
            sonando = None
            if t >= t_fin_lista:
                sonando = int((t - t_fin_lista) / 0.6) % len(pistas)
            for n, capa in enumerate(capas_pista):
                p = _ease_out(_prog(t, t_tracklist + 0.3 + n * paso_pista, 0.35))
                if p <= 0:
                    continue
                y = track_y0 + 80 + n * TRACK_PASO
                if sonando == n:
                    ImageDraw.Draw(frame).rectangle([96, y - 6, ANCHO - 96, y + TRACK_PASO - 10], fill=(244, 236, 214))
                frame.paste(capa, (int(60 * (1 - p)), y), _alpha(capa, p))
                if sonando == n:
                    ImageDraw.Draw(frame).polygon([(66, y + 8), (66, y + 36), (88, y + 22)], fill=ROJO)

            # Llamada a la bio con un leve vaivén
            p_cta = _ease_out(_prog(t, t_cta, 0.5))
            if p_cta > 0:
                vaiven = int(4 * math.sin((t - t_cta) * 5)) if p_cta >= 1 else 0
                frame.paste(capa_cta, (vaiven, y_cta + int(30 * (1 - p_cta))), _alpha(capa_cta, p_cta))

            p_out = (t - (duracion - 0.5)) / 0.5
            if p_out > 0:
                frame = Image.blend(frame, negro, min(1.0, p_out))
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "ignore")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg falló: {err.strip()[:500]}")
    return salida


def _alpha(capa: Image.Image, opacidad: float) -> Image.Image:
    if opacidad >= 1:
        return capa
    a = capa.getchannel("A").point(lambda v: int(v * max(0.0, opacidad)))
    out = capa.copy()
    out.putalpha(a)
    return out


if __name__ == "__main__":
    # Uso: python -m src.video_gen "Título del episodio" "Banda - Canción" "Banda - Canción" ...
    import sys

    if len(sys.argv) < 3:
        print('Uso: python -m src.video_gen "Título del episodio" "Banda - Canción" ["Banda - Canción" ...]')
        sys.exit(1)
    pares = []
    for arg in sys.argv[2:]:
        banda, _, cancion = arg.partition(" - ")
        pares.append((banda, cancion))
    destino = Path(__file__).resolve().parent.parent / "generado"
    print(generar_video_vertical(pares, sys.argv[1], destino))
