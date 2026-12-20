# -*- coding: utf-8 -*-
"""
Flujo principal: revisar RSS (lunes 8h/9h/10h), generar borrador y enviar a Telegram.
Ejecutar con: python main.py
Con bandas manuales (si no se extrajeron del feed): BANDAS="Artista 1, Artista 2" python main.py
En GitHub Actions lo lanza .github/workflows/revision-lunes.yml (lunes por la mañana).
En local, con cron: 0 8,9,10 * * 1 cd /ruta/al/repo && python main.py
"""
import os
import sys
from pathlib import Path
from typing import Optional

# Asegurar que se importe config desde la raíz
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import ELEVENLABS_API_KEY, OUTPUT_DIR, LOGO_PATH, RSS_URL
from src.rss import (
    episodio_ya_procesado,
    marcar_episodio_procesado,
    obtener_ultimo_episodio,
)
from src.image_gen import generar_imagen
from src.image_collage import generar_collage, generar_collage_con_imagenes
from src.video_gen import generar_video_vertical, separar_titulo
from src.locucion import generar_locucion, guion_locucion
from src.musica import descargar_preescucha
from src.canciones import buscar_canciones, buscar_sintonia, leer_carpeta
from src.copy_gen import generar_copy_y_hashtags
from src.estado_borrador import guardar_borrador
from src.telegram_send import enviar_borrador, enviar_sin_bandas


ARCHIVO_ESTADO = OUTPUT_DIR / "ultimo_episodio.txt"


def _limpiar_imagenes_antiguas() -> None:
    """Borra las imágenes del episodio anterior para que la carpeta de estado no crezca."""
    for p in OUTPUT_DIR.glob("aah_*.png"):
        p.unlink()


def main(bandas_manual: Optional[str] = None) -> int:
    if not RSS_URL:
        print("Configura RSS_URL en .env")
        return 1
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    ep = obtener_ultimo_episodio(RSS_URL)
    if not ep:
        print("No se pudo obtener el feed o no hay episodios.")
        return 0
    if episodio_ya_procesado(ep.guid, str(ARCHIVO_ESTADO)):
        print(f"Episodio ya procesado: {ep.titulo}")
        return 0

    # Si no hay bandas, usar BANDAS en env o avisar por Telegram y bloquear
    if bandas_manual is None:
        bandas_manual = os.getenv("BANDAS", "")
    bandas_manual = bandas_manual.strip()
    if not ep.bandas:
        if bandas_manual:
            ep.bandas = [b.strip() for b in bandas_manual.split(",") if b.strip()]
        if not ep.bandas:
            enviar_sin_bandas(ep.titulo, ep.guid)
            print("Episodio sin bandas. Enviado aviso a Telegram. Para desbloquear: /bandas A, B, C en el bot (o BANDAS=\"A, B, C\" python main.py)")
            return 0

    _limpiar_imagenes_antiguas()

    # Generar imágenes: collage con portadas reales (iTunes) como principal
    imagenes = []
    if ep.bandas_y_canciones:
        try:
            collage = generar_collage_con_imagenes(
                ep.bandas_y_canciones,
                ep.titulo,
                OUTPUT_DIR,
                prefijo="aah",
            )
            imagenes.append(collage)
        except Exception:
            try:
                collage = generar_collage(ep.bandas_y_canciones, ep.titulo, OUTPUT_DIR, prefijo="aah")
                imagenes.append(collage)
            except Exception:
                pass
    variantes_logo = generar_imagen(LOGO_PATH, ep.titulo, OUTPUT_DIR, prefijo="aah")
    imagenes.extend(variantes_logo)
    imagen_principal = imagenes[0]

    # Vídeo vertical 9:16 para TikTok y Reels (estilo cinta de casete con el tracklist)
    video_path = None
    try:
        pistas = (ep.bandas_y_canciones or [(b, "") for b in ep.bandas])[:7]
        locucion, fragmentos, sintonia = None, None, None
        num, _ = separar_titulo(ep.titulo)
        # Si subisteis la carpeta del episodio (repositorio AAH-canciones), manda su orden
        carpeta = leer_carpeta(num) if num else []
        if carpeta:
            pistas = [(c["banda"], c["cancion"]) for c in carpeta][:7]
        if ELEVENLABS_API_KEY:
            # Voz que nombra las bandas + un fragmento de cada canción (licencia OK para redes)
            try:
                guion = guion_locucion(ep.titulo, [b for b, _ in pistas], num)
                locucion = generar_locucion(guion, OUTPUT_DIR / "aah_locucion.mp3")
                # Primero las canciones que subís a canciones/<episodio>/; si falta alguna, iTunes
                fragmentos = buscar_canciones(pistas, num)
                sintonia = buscar_sintonia(num)
                for i, (b, c) in enumerate(pistas):
                    if fragmentos[i] is None and c:
                        fragmentos[i] = descargar_preescucha(b, c, OUTPUT_DIR / f"aah_fragmento_{i}.m4a")
            except Exception as e:
                print(f"Sin locución (se hace el vídeo corto sin voz): {e}")
                locucion, fragmentos = None, None
        video_path = generar_video_vertical(
            pistas, ep.titulo, OUTPUT_DIR, prefijo="aah", locucion=locucion, fragmentos=fragmentos,
            sintonia=sintonia,
        )
    except Exception as e:
        print(f"No se pudo generar el vídeo vertical: {e}")
    # La voz y los fragmentos ya van dentro del vídeo: no se guardan en el estado del bot
    for tmp in [OUTPUT_DIR / "aah_locucion.mp3", *OUTPUT_DIR.glob("aah_fragmento_*.m4a")]:
        tmp.unlink(missing_ok=True)

    # Copy y hashtags por red
    copies = generar_copy_y_hashtags(ep.titulo, ep.bandas, usar_ia=True)

    # Guardar borrador para que el bot pueda publicar al aprobar
    guardar_borrador(
        guid=ep.guid,
        titulo=ep.titulo,
        bandas=ep.bandas,
        copies=copies,
        imagen_path=str(imagen_principal),
        imagenes_extra=[str(p) for p in imagenes[1:]],
        video_path=str(video_path) if video_path else None,
    )

    # Enviar a Telegram para revisión
    ok = enviar_borrador(
        imagen_path=imagen_principal,
        titulo=ep.titulo,
        bandas=ep.bandas,
        copies=copies,
        guid=ep.guid,
        video_path=video_path,
    )
    if ok:
        marcar_episodio_procesado(ep.guid, str(ARCHIVO_ESTADO))
        print("Borrador enviado a Telegram. Revisa y usa /publicar_x en el bot para publicar en X.")
    else:
        print("Borrador generado en generado/ pero no se pudo enviar a Telegram (revisa TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
