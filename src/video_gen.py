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


def separar_titulo(titulo: str) -> Tuple[str, str]:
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


# --- Audio: locución + fragmentos de canciones ---
SR = 44100
FRAGMENTO = 3.0       # segundos de canción sola tras nombrar cada banda
SINTONIA_SOLA = 1.5   # segundos de sintonía sola antes de que hable el avatar
FUNDIDO = 0.45        # solape entre una canción y la siguiente
VOL_FONDO = 0.22      # canción por debajo de la voz
VOL_FRAGMENTO = 0.85  # canción sola
INICIO_PREESCUCHA = 8.0  # segundo de la preescucha desde el que se toma el fragmento


def _leer_audio(ruta: Path):
    """Decodifica cualquier audio a float32 estéreo 44.1 kHz con ffmpeg."""
    import numpy as np

    out = subprocess.run(
        [_ffmpeg_exe(), "-v", "error", "-i", str(ruta), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).copy()


def _elegir_fragmento(audio, largo: float = 8.0):
    """
    De una canción completa toma el tramo con más energía (suele ser el estribillo)
    entre el 25 % y el 75 % del tema. De una preescucha corta, empieza en el segundo 8.
    """
    import numpy as np

    dur = len(audio) / SR
    if dur < 60:
        ini = int(INICIO_PREESCUCHA * SR) if dur > INICIO_PREESCUCHA * 1.5 else 0
        return _a_golpe(audio[ini:])
    mono = np.abs(audio).mean(axis=1)
    paso = SR // 2
    n = len(mono) // paso
    energia = mono[: n * paso].reshape(n, paso).mean(axis=1)
    ventana = int(largo * 2)
    suma = np.convolve(energia, np.ones(ventana), "valid")
    lo, hi = int(n * 0.25), max(int(n * 0.25) + 1, min(len(suma), int(n * 0.75)))
    mejor = lo + int(np.argmax(suma[lo:hi]))
    return _a_golpe(audio[mejor * paso:])


def _a_golpe(audio, margen: float = 1.5):
    """Adelanta el inicio al golpe más fuerte del primer segundo y medio, para no entrar a mitad de compás."""
    import numpy as np

    trozo = np.abs(audio[: int(margen * SR)]).mean(axis=1)
    ventana = SR // 50  # 20 ms
    n = len(trozo) // ventana
    if n < 3:
        return audio
    rms = np.sqrt((trozo[: n * ventana].reshape(n, ventana) ** 2).mean(axis=1))
    golpe = int(np.argmax(np.diff(rms))) + 1
    return audio[max(0, golpe * ventana - SR // 100):]


def _envolvente(n: int, sube: float, baja: float):
    import numpy as np

    env = np.ones(n, dtype=np.float32)
    a, b = min(n, int(sube * SR)), min(n, int(baja * SR))
    if a:
        env[:a] = np.linspace(0, 1, a)
    if b:
        env[n - b:] *= np.linspace(1, 0, b)
    return env[:, None]


NIVEL_VOZ = -16.0     # dBFS (RMS de las partes con voz)
NIVEL_MUSICA = -15.0  # dBFS (RMS de cada fragmento a volumen pleno)


def _a_volumen(x, objetivo_db):
    """Escala la señal para que su RMS (sin contar silencios) quede en objetivo_db."""
    import numpy as np

    if x is None or not len(x):
        return x
    mono = np.abs(x).mean(axis=1)
    bloque = 2205  # 50 ms
    n = len(mono) // bloque
    if n == 0:
        return x
    rms = np.sqrt((mono[: n * bloque].reshape(n, bloque) ** 2).mean(axis=1))
    activos = rms[rms > rms.max() * 0.1]
    if not len(activos):
        return x
    actual = 20 * np.log10(np.sqrt((activos ** 2).mean()) + 1e-12)
    return (x * 10 ** ((objetivo_db - actual) / 20)).astype(np.float32)


def _plan_con_locucion(voz, palabras, pistas, fragmentos, sintonia=None):
    """
    Monta la pista de audio como un programa de radio: la voz presenta cada banda
    («Abrimos con Temples») con su canción ya sonando por debajo; al acabar la
    frase la canción sube, y la siguiente entra encadenada con un fundido.
    Devuelve (audio_mezcla, pista_solo_voz, tiempos).
    tiempos = {"pistas": [(inicio, fin), ...], "outro": t, "total": t}
    """
    import numpy as np

    from src.locucion import localizar_bandas

    # Iguala volúmenes: las canciones masterizadas suenan mucho más fuerte que la voz
    voz = _a_volumen(voz, NIVEL_VOZ)
    if fragmentos:
        fragmentos = [_a_volumen(f, NIVEL_MUSICA) if f is not None else None for f in fragmentos]
    if sintonia is not None:
        sintonia = _a_volumen(sintonia, NIVEL_MUSICA)

    marcas = localizar_bandas(palabras, [b for b, _ in pistas])
    dur_voz = len(voz) / SR
    validos = [i for i, m in enumerate(marcas) if m]

    # Trozos de voz: intro (hasta antes de la primera frase), una frase por banda
    # (cortada justo tras su nombre) y el cierre.
    def inicio_frase(i):
        """Comienzo de la frase que nombra a la banda i: primera palabra tras el nombre anterior."""
        ini_nombre = marcas[i][0]
        previas = [p for p in palabras if float(p["end"]) <= ini_nombre]
        k = len(previas)
        # retrocede hasta 3 palabras ("Y cerramos con", "Abrimos con") sin pasar del nombre anterior
        limite = marcas[validos[validos.index(i) - 1]][1] if validos.index(i) > 0 else 0.0
        j = k
        while j > 0 and k - j < 3 and float(palabras[j - 1]["start"]) >= limite and not str(palabras[j - 1]["text"]).endswith((".", "!", "?", "…")):
            j -= 1
        return float(palabras[j]["start"]) - 0.05 if j < len(palabras) else ini_nombre

    trozos = []
    if validos:
        cortes = [inicio_frase(i) for i in validos]
        trozos.append((0.0, max(0.0, cortes[0])))
        for n, i in enumerate(validos):
            # tras el nombre, un respiro de 0.12 s sin pisar la frase siguiente
            tope = cortes[n + 1] if n + 1 < len(cortes) else dur_voz
            fin = min(dur_voz, marcas[i][1] + 0.12, max(marcas[i][1], tope))
            trozos.append((cortes[n], fin))
        trozos.append((trozos[-1][1], dur_voz))
    else:
        trozos = [(0.0, dur_voz)]

    def seg(a, b):
        return voz[int(a * SR): int(b * SR)]

    eventos_voz, eventos_musica = [], []  # (inicio_s, señal) / (inicio_s, señal, ganancia)
    t = 0.0
    intro = seg(*trozos[0])
    # Sintonía: suena sola un momento, baja bajo la intro y se apaga al entrar la primera canción
    entrada = 0.0
    if sintonia is not None and len(sintonia):
        entrada = SINTONIA_SOLA
        sonido = np.abs(sintonia).max(axis=1)
        ini = int(np.argmax(sonido > 0.02)) if (sonido > 0.02).any() else 0
        dur_s = entrada + len(intro) / SR + 0.15 + 0.5
        largo = int(dur_s * SR)
        m = sintonia[ini: ini + largo]
        if len(m) < largo:
            m = np.pad(m, ((0, largo - len(m)), (0, 0)))
        g = np.full(largo, VOL_FRAGMENTO, dtype=np.float32)
        a, b = int((entrada - 0.25) * SR), int(entrada * SR)
        g[a:b] = np.linspace(VOL_FRAGMENTO, VOL_FONDO, b - a)
        g[b:] = VOL_FONDO
        g *= _envolvente(largo, 0.02, 0.6)[:, 0]
        eventos_musica.append((0.0, m * g[:, None]))
    eventos_voz.append((entrada, intro))
    t = entrada + len(intro) / SR + 0.15
    tiempos_pista = [None] * len(pistas)
    ultima = None
    for n, i in enumerate(validos):
        v = seg(*trozos[n + 1])
        dv = len(v) / SR
        eventos_voz.append((t, v))
        es_ultima = n == len(validos) - 1
        outro_len = (trozos[-1][1] - trozos[-1][0]) if es_ultima else 0.0
        f = fragmentos[i] if fragmentos and i < len(fragmentos) else None
        # la canción saliente ya está casi apagada cuando arranca la frase siguiente
        dur_m = dv + FRAGMENTO + (outro_len + 1.0 if es_ultima else 0.15)
        if f is not None:
            largo = int(dur_m * SR)
            m = f[:largo]
            if len(m) < largo:
                m = np.pad(m, ((0, largo - len(m)), (0, 0)))
            g = np.full(largo, VOL_FRAGMENTO, dtype=np.float32)
            rampa = int(0.25 * SR)
            fin_voz = min(largo, int((dv + 0.08) * SR))  # sube cuando la voz ha terminado de verdad
            g[:fin_voz] = VOL_FONDO
            g[fin_voz: fin_voz + rampa] = np.linspace(VOL_FONDO, VOL_FRAGMENTO, len(g[fin_voz: fin_voz + rampa]))
            if es_ultima:  # baja otra vez bajo la voz del cierre y se apaga
                ini_out = int((dv + FRAGMENTO) * SR)
                g[ini_out - rampa: ini_out] = np.linspace(VOL_FRAGMENTO, VOL_FONDO, rampa)
                g[ini_out:] = VOL_FONDO
                g *= _envolvente(largo, 0.12, 1.2)[:, 0]
            else:
                g *= _envolvente(largo, 0.12, FUNDIDO)[:, 0]
            eventos_musica.append((t, m * g[:, None]))
            ultima = f
        siguiente = t + dv + (FRAGMENTO if f is not None else 0.5)
        tiempos_pista[i] = (t, siguiente)
        t = siguiente
    t_outro = t
    outro = seg(*trozos[-1]) if validos else np.zeros((0, 2), dtype=np.float32)
    if validos:
        eventos_voz.append((t, outro))
        t += len(outro) / SR + 0.9

    total = int(t * SR) + 1
    mezcla = np.zeros((total, 2), dtype=np.float32)
    solo_voz = np.zeros((total, 2), dtype=np.float32)
    for ini, señal in eventos_musica:
        a = int(ini * SR)
        b = min(total, a + len(señal))
        mezcla[a:b] += señal[: b - a]
    for ini, señal in eventos_voz:
        a = int(ini * SR)
        b = min(total, a + len(señal))
        mezcla[a:b] += señal[: b - a]
        solo_voz[a:b] += señal[: b - a]
    pico = float(np.abs(mezcla).max()) or 1.0
    if pico > 0.98:
        mezcla *= 0.98 / pico
    for i, tp in enumerate(tiempos_pista):
        if tp is None:
            prev_fin = max([x[1] for x in tiempos_pista[:i] if x] or [len(intro) / SR])
            tiempos_pista[i] = (prev_fin, prev_fin)
    return mezcla, solo_voz, {"pistas": tiempos_pista, "outro": t_outro, "total": total / SR}


def _cargar_avatar(nombre: str, diametro: int):
    """Avatar recortado en círculo con borde. Devuelve (imagen, boca_xy, boca_ancho) a escala."""
    ruta = Path(__file__).resolve().parent.parent / "assets" / "avatares" / f"{nombre}.png"
    if not ruta.exists():
        return None
    datos = AVATARES.get(nombre, {})
    img = Image.open(ruta).convert("RGB")
    esc = diametro / img.width
    img = img.resize((diametro, diametro), Image.Resampling.LANCZOS)
    borde = 10
    lienzo = Image.new("RGBA", (diametro + 2 * borde, diametro + 2 * borde), (0, 0, 0, 0))
    d = ImageDraw.Draw(lienzo)
    d.ellipse([0, 0, diametro + 2 * borde - 1, diametro + 2 * borde - 1], fill=CARCASA)
    mascara = Image.new("L", (diametro, diametro), 0)
    ImageDraw.Draw(mascara).ellipse([0, 0, diametro - 1, diametro - 1], fill=255)
    lienzo.paste(img, (borde, borde), mascara)
    bx, by = datos.get("boca", (img.width // 2, int(img.height * 0.7)))
    return lienzo, (borde + int(bx * esc), borde + int(by * esc)), int(datos.get("boca_ancho", 40) * esc)


# Posición de la boca en cada avatar (en píxeles de la imagen original de 280x280)
AVATARES = {
    "ibanez": {"boca": (143, 196), "boca_ancho": 44},
}


def generar_video_vertical(
    bandas_y_canciones: Sequence[Tuple[str, str]],
    titulo_episodio: str,
    output_dir: Path,
    prefijo: str = "aah",
    duracion: float = 10.0,
    fps: int = 30,
    audio_path: Optional[Path] = None,
    locucion: Optional[Tuple[Path, list]] = None,
    fragmentos: Optional[Sequence[Optional[Path]]] = None,
    avatar: Optional[str] = "ibanez",
    sintonia: Optional[Path] = None,
) -> Path:
    """
    Crea el MP4 vertical "cinta de casete" con el tracklist del episodio.
    bandas_y_canciones: [(banda, canción), ...] (la canción puede ir vacía); se muestran hasta 7.

    Con `locucion` (ruta del audio, palabras con tiempos de src.locucion) el vídeo dura
    lo que la voz: tras nombrar cada banda suena un fragmento de su canción
    (`fragmentos`, una ruta de audio por pista o None), el tracklist avanza a ese
    ritmo y el avatar mueve la boca con la voz.
    Sin locución: 10 s con animación fija y `audio_path` (o silencio) de fondo.
    """
    import numpy as np

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pistas = [(b.strip(), (c or "").strip()) for b, c in bandas_y_canciones if b and b.strip()][:7]
    if not pistas:
        raise ValueError("Se necesita al menos una banda para el tracklist")

    num, texto_titulo = separar_titulo(titulo_episodio)
    random.seed(titulo_episodio)

    # --- Audio y tiempos ---
    mezcla_wav = None
    nivel_voz = None
    t_titulo = (0.7, 1.0)
    t_tracklist = 1.6
    if locucion:
        voz = _leer_audio(Path(locucion[0]))
        frags = None
        if fragmentos:
            frags = []
            for f in list(fragmentos)[: len(pistas)]:
                try:
                    a = _leer_audio(Path(f)) if f else None
                    frags.append(_elegir_fragmento(a) if a is not None else None)
                except Exception:
                    frags.append(None)
        sint = None
        if sintonia:
            try:
                sint = _leer_audio(Path(sintonia))
            except Exception:
                sint = None
        audio, solo_voz, tiempos = _plan_con_locucion(voz, locucion[1], pistas, frags, sint)
        duracion = tiempos["total"]
        mezcla_wav = output_dir / f"{prefijo}_video_audio.wav"
        import wave

        with wave.open(str(mezcla_wav), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        audio_path = mezcla_wav
        # Nivel de la voz por fotograma (para la boca del avatar)
        por_frame = SR // fps
        mono = np.abs(solo_voz).mean(axis=1)
        n_fr = int(len(mono) / por_frame) + 1
        mono = np.pad(mono, (0, n_fr * por_frame - len(mono)))
        rms = np.sqrt((mono.reshape(n_fr, por_frame) ** 2).mean(axis=1))
        nivel_voz = np.clip(rms / (np.percentile(rms[rms > 0], 90) if (rms > 0).any() else 1), 0, 1)
        aparece = [tp[0] for tp in tiempos["pistas"]]
        sonando_de = tiempos["pistas"]
        t_cta = tiempos["outro"]
        t_tracklist = max(0.9, aparece[0] - 0.6)
    else:
        paso_pista = min(0.45, (duracion * 0.45) / max(1, len(pistas)))
        aparece = [t_tracklist + 0.3 + n * paso_pista for n in range(len(pistas))]
        t_fin_lista = aparece[-1] + 0.3
        sonando_de = None
        t_cta = min(t_fin_lista + 0.3, duracion - 2.5)

    # --- Capas estáticas ---
    fondo = ImageChops.overlay(Image.new("RGB", (ANCHO, ALTO), PAPEL), _grano((ANCHO, ALTO)))
    casete = _dibujar_casete_base(num)

    f_titulo = _font("marker", 44)
    lineas_titulo = _wrap(texto_titulo, f_titulo, LAB[2] - LAB[0] - 60, 2)
    capa_titulo = Image.new("RGBA", (LAB[2] - LAB[0], 110), (0, 0, 0, 0))
    dt = ImageDraw.Draw(capa_titulo)
    for k, linea in enumerate(lineas_titulo):
        dt.text((30, k * 50), linea, font=f_titulo, fill=AZUL_BOLI)

    av = _cargar_avatar(avatar, 290) if (avatar and locucion) else None
    f_banda, f_cancion, f_num = _font("monob", 38), _font("mono", 28), _font("monob", 38)
    max_w = (ANCHO - 200 - 110) if av is None else 430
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
        "-c:a", "aac", "-b:a", "160k",
        "-af", f"afade=t=out:st={max(0.0, duracion - 0.6):.2f}:d=0.6",
        "-t", f"{duracion:.2f}",
        str(salida),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    negro = Image.new("RGB", (ANCHO, ALTO), (0, 0, 0))
    av_x, av_y = 660, track_y0 + 30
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
            if sonando_de is not None:
                for n, (a, b) in enumerate(sonando_de):
                    if a <= t < max(b, a + 0.01) and t < t_cta:
                        sonando = n
            elif t >= t_fin_lista:
                sonando = int((t - t_fin_lista) / 0.6) % len(pistas)
            for n, capa in enumerate(capas_pista):
                p = _ease_out(_prog(t, aparece[n], 0.35))
                if p <= 0:
                    continue
                y = track_y0 + 80 + n * TRACK_PASO
                if sonando == n:
                    ancho_resalte = ANCHO - 96 if av is None else av_x - 20
                    ImageDraw.Draw(frame).rectangle([96, y - 6, ancho_resalte, y + TRACK_PASO - 10], fill=(244, 236, 214))
                frame.paste(capa, (int(60 * (1 - p)), y), _alpha(capa, p))
                if sonando == n:
                    ImageDraw.Draw(frame).polygon([(66, y + 8), (66, y + 36), (88, y + 22)], fill=ROJO)

            # Avatar: entra con rebote, se balancea y mueve la boca con la voz
            if av is not None:
                img_av, (bx, by), bw = av
                p_av = _ease_out_back(_prog(t, 0.3, 0.6))
                if p_av > 0:
                    nivel = float(nivel_voz[min(i, len(nivel_voz) - 1)]) if nivel_voz is not None else 0.0
                    cara = img_av.copy()
                    if nivel > 0.12:
                        dcar = ImageDraw.Draw(cara)
                        alto = max(4, int(bw * 0.55 * nivel))
                        dcar.ellipse([bx - bw // 2, by - alto // 3, bx + bw // 2, by + alto], fill=(90, 30, 30))
                        dcar.ellipse([bx - bw // 3, by + alto // 2, bx + bw // 3, by + alto], fill=(190, 80, 80))
                    ang = 3 * math.sin(t * 2.2) + 4 * nivel
                    cara = cara.rotate(ang, resample=Image.BICUBIC, expand=False)
                    esc = max(0.05, p_av)
                    if esc != 1:
                        tam = max(1, int(cara.width * esc))
                        cara = cara.resize((tam, tam), Image.Resampling.BILINEAR)
                    cx = av_x + (img_av.width - cara.width) // 2
                    cy = av_y + (img_av.height - cara.height) // 2 - int(6 * nivel)
                    frame.paste(cara, (cx, cy), cara)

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
    if mezcla_wav and mezcla_wav.exists():
        mezcla_wav.unlink()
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
