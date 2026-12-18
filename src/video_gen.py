# -*- coding: utf-8 -*-
"""
Genera un vídeo corto vertical (9:16, 1080x1920) para TikTok y Reels
a partir del collage del episodio y su título.

Composición (sin dependencias de vídeo pesadas: Pillow dibuja cada fotograma
y ffmpeg lo codifica a MP4 H.264 + AAC, el formato que piden TikTok e Instagram):
- Fondo: el propio collage ampliado, desenfocado y oscurecido.
- Arriba: "A ALTAS HORAS".
- Centro: el collage con entrada suave y zoom lento (efecto Ken Burns).
- Debajo: título del episodio que sube y aparece.
- Bajo el título: "ESCÚCHALO EN BIO" con un pulso sutil.
Todo el contenido queda por encima del ~20 % inferior, que tapan los textos de TikTok y Reels.

ffmpeg: se usa el binario de `imageio-ffmpeg` (se instala con pip) o, si no está,
el `ffmpeg` del sistema (brew install ffmpeg).
"""
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ANCHO, ALTO = 1080, 1920
COLOR_FONDO = (45, 25, 30)  # Granate oscuro, igual que el collage
COLOR_MARCA = (206, 76, 88)
COLOR_CTA = (230, 200, 205)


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


def _get_font(size: int):
    base = Path(__file__).resolve().parent.parent
    bebas = base / "fonts" / "BebasNeue-Regular.ttf"
    if bebas.exists():
        try:
            return ImageFont.truetype(str(bebas), size)
        except OSError:
            pass
    try:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)
    except OSError:
        return ImageFont.load_default()


def _wrap(texto: str, font, max_w: int) -> List[str]:
    lineas, actual = [], []
    for palabra in texto.split():
        prueba = " ".join(actual + [palabra])
        bbox = font.getbbox(prueba)
        if bbox[2] - bbox[0] <= max_w or not actual:
            actual.append(palabra)
        else:
            lineas.append(" ".join(actual))
            actual = [palabra]
    if actual:
        lineas.append(" ".join(actual))
    return lineas


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _progreso(t: float, inicio: float, dur: float) -> float:
    return _ease_out((t - inicio) / dur) if dur > 0 else 1.0


def _capa_texto(lineas: List[str], font, color, interlineado: float = 1.1) -> Image.Image:
    """Renderiza un bloque de texto centrado en una capa RGBA transparente."""
    alto_linea = int(font.size * interlineado)
    capa = Image.new("RGBA", (ANCHO, alto_linea * len(lineas) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for i, linea in enumerate(lineas):
        bbox = font.getbbox(linea)
        x = (ANCHO - (bbox[2] - bbox[0])) // 2 - bbox[0]
        y = i * alto_linea
        # Sombra para legibilidad sobre el fondo
        d.text((x + 3, y + 3), linea, fill=(0, 0, 0, 170), font=font)
        d.text((x, y), linea, fill=color + (255,), font=font)
    return capa


def _con_opacidad(capa: Image.Image, alpha: float) -> Image.Image:
    if alpha >= 1:
        return capa
    a = capa.getchannel("A").point(lambda v: int(v * max(0.0, alpha)))
    out = capa.copy()
    out.putalpha(a)
    return out


def generar_video_vertical(
    collage_path: Path,
    titulo_episodio: str,
    output_dir: Path,
    prefijo: str = "aah",
    duracion: float = 8.0,
    fps: int = 30,
    audio_path: Optional[Path] = None,
) -> Path:
    """
    Crea un MP4 vertical 1080x1920 a partir del collage y el título.
    Si se pasa audio_path, se usa como pista de audio (se corta a la duración);
    si no, el vídeo lleva una pista de audio en silencio (algunas plataformas
    procesan peor los vídeos sin pista de audio).
    Devuelve la ruta del vídeo generado.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    collage = Image.open(collage_path).convert("RGB")

    # --- Elementos estáticos (se calculan una vez) ---
    # Fondo: collage cubriendo 9:16, desenfocado y oscurecido
    escala = max(ANCHO / collage.width, ALTO / collage.height)
    fondo = collage.resize(
        (int(collage.width * escala) + 1, int(collage.height * escala) + 1), Image.Resampling.LANCZOS
    )
    fx, fy = (fondo.width - ANCHO) // 2, (fondo.height - ALTO) // 2
    fondo = fondo.crop((fx, fy, fx + ANCHO, fy + ALTO)).filter(ImageFilter.GaussianBlur(40))
    fondo = Image.blend(fondo, Image.new("RGB", (ANCHO, ALTO), COLOR_FONDO), 0.55)

    # Collage central: ancho 900 px con zoom lento hasta 1.06
    lado_base = 900
    zoom_max = 1.06
    lado_max = int(lado_base * zoom_max)
    collage_max = collage.resize((lado_max, lado_max), Image.Resampling.LANCZOS)
    collage_y = 230

    # Marca superior
    font_marca = _get_font(96)
    capa_marca = _capa_texto(["A ALTAS HORAS"], font_marca, (255, 255, 255))
    marca_y = 90

    # Título (hasta 3 líneas; se reduce la fuente si no cabe)
    titulo = titulo_episodio.strip()
    for tam in (88, 76, 66, 58):
        font_tit = _get_font(tam)
        lineas_tit = _wrap(titulo, font_tit, ANCHO - 120)
        if len(lineas_tit) <= 3:
            break
    if len(lineas_tit) > 3:
        lineas_tit = lineas_tit[:3]
        lineas_tit[-1] = lineas_tit[-1].rstrip(".,;: ") + "…"
    capa_tit = _capa_texto(lineas_tit, font_tit, (255, 255, 255))
    tit_y = collage_y + lado_max + 40

    # CTA inferior
    font_cta = _get_font(64)
    capa_cta = _capa_texto(["ESCÚCHALO EN BIO"], font_cta, COLOR_CTA)
    # Justo bajo el título: la franja inferior (~20 %) la tapan los textos de TikTok/Reels
    cta_y = tit_y + capa_tit.height + 20

    # --- Codificación con ffmpeg (fotogramas RGB por stdin) ---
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

    n_frames = int(round(duracion * fps))
    try:
        for i in range(n_frames):
            t = i / fps
            frame = fondo.copy()

            # Marca: aparece en 0.0-0.5 s
            frame.paste(capa_marca, (0, marca_y), _con_opacidad(capa_marca, _progreso(t, 0.0, 0.5)))
            # Línea de acento bajo la marca, crece de 0 a 240 px
            ancho_linea = int(240 * _progreso(t, 0.2, 0.6))
            if ancho_linea > 0:
                ImageDraw.Draw(frame).rectangle(
                    [(ANCHO - ancho_linea) // 2, marca_y + 112, (ANCHO + ancho_linea) // 2, marca_y + 118],
                    fill=COLOR_MARCA,
                )

            # Collage: entra 0.2-1.0 s (opacidad + escala 0.92→1) y luego zoom lento
            p_in = _progreso(t, 0.2, 0.8)
            if p_in > 0:
                zoom = 1.0 + (zoom_max - 1.0) * (t / duracion)
                lado = int(lado_base * zoom * (0.92 + 0.08 * p_in))
                img_c = collage_max.resize((lado, lado), Image.Resampling.BILINEAR)
                cx = (ANCHO - lado) // 2
                cy = collage_y + (lado_max - lado) // 2
                if p_in < 1:
                    mask = Image.new("L", img_c.size, int(255 * p_in))
                    frame.paste(img_c, (cx, cy), mask)
                else:
                    frame.paste(img_c, (cx, cy))

            # Título: sube 60 px y aparece en 0.9-1.6 s
            p_tit = _progreso(t, 0.9, 0.7)
            if p_tit > 0:
                dy = int(60 * (1 - p_tit))
                frame.paste(capa_tit, (0, tit_y + dy), _con_opacidad(capa_tit, p_tit))

            # CTA: aparece en 1.8-2.3 s y luego late suavemente
            p_cta = _progreso(t, 1.8, 0.5)
            if p_cta > 0:
                frame.paste(capa_cta, (0, cta_y), _con_opacidad(capa_cta, p_cta))
                pulso = (i // (fps // 2)) % 2 if t > 2.5 else 0
                if pulso:
                    ImageDraw.Draw(frame).rectangle(
                        [ANCHO // 2 - 120, cta_y + 86, ANCHO // 2 + 120, cta_y + 92], fill=COLOR_MARCA
                    )

            # Fundido a negro el último medio segundo
            p_out = (t - (duracion - 0.5)) / 0.5
            if p_out > 0:
                frame = Image.blend(frame, Image.new("RGB", (ANCHO, ALTO), (0, 0, 0)), min(1.0, p_out))

            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "ignore")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg falló: {err.strip()[:500]}")
    return salida


if __name__ == "__main__":
    # Uso: python -m src.video_gen ruta/collage.png "Título del episodio" [ruta/audio.mp3]
    import sys

    if len(sys.argv) < 3:
        print('Uso: python -m src.video_gen ruta/collage.png "Título del episodio" [ruta/audio.mp3]')
        sys.exit(1)
    audio = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    destino = Path(__file__).resolve().parent.parent / "generado"
    print(generar_video_vertical(Path(sys.argv[1]), sys.argv[2], destino, audio_path=audio))
