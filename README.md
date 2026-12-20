# Auto AAH RRSS

Automatización **gratuita** para publicar en **X**, **Instagram** y **TikTok** cuando sale un nuevo episodio de **A Altas Horas** (Ivoox). Incluye revisión previa por Telegram.

## Qué hace

1. **Lunes 8:00, 9:00 y 10:00** (o cuando ejecutes el script): consulta el feed RSS del podcast.
2. Si hay **episodio nuevo**:
   - Extrae **bandas** de la descripción del episodio.
   - Si no hay bandas → te avisa por **Telegram** y **bloquea** hasta que confirmes (respondiendo con la lista).
   - Si hay bandas → genera **variantes de imagen** (logo + título) y **textos** por red (X, Instagram, TikTok) con tono cercano/irónico y “enlace en bio”.
3. Te envía el **borrador a Telegram** (imagen + textos + hashtags).
4. Tú **revisas** y, cuando quieras, usas el bot: **/publicar_x** para publicar en X. Para Instagram y TikTok se generan los assets en la carpeta `generado/` para que puedas subirlos manualmente (o conectar APIs después).

## Requisitos (todo gratuito)

- Python 3.10+
- Cuenta en **X** (Twitter) y en **Telegram**
- Opcional: **Groq** (gratis) para generar copy con IA; si no, se usa plantilla

## Instalación

```bash
cd "/Applications/Auto AAH RRSS"
python3 -m venv venv
source venv/bin/activate   # En Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edita .env con tus claves
```

## Configuración (.env)

1. **RSS_URL**: URL del feed RSS del podcast en Ivoox (en la página del podcast, opción RSS/suscripción).
2. **Telegram**: crea un bot con [@BotFather](https://t.me/BotFather), copia el token a `TELEGRAM_BOT_TOKEN`. Envía `/start` a tu bot y obtén tu `TELEGRAM_CHAT_ID` (puedes usar [@userinfobot](https://t.me/userinfobot) tras escribir al bot).
3. **X (Twitter)**: en [developer.twitter.com](https://developer.twitter.com) crea un proyecto y una app, genera API Key, Secret, Access Token y Access Token Secret; rellena las variables `TWITTER_*` en `.env`.
4. **Opcional – Groq**: en [groq.com](https://groq.com) crea una API key y ponla en `GROQ_API_KEY` para que el copy se genere con IA.

Puedes usar tu bot **@MrChorusman_bot**: pon su token en `TELEGRAM_BOT_TOKEN` y tu chat id en `TELEGRAM_CHAT_ID`.

## Uso

### Revisar si hay episodio nuevo y generar borrador

```bash
python main.py
```

Si hay episodio nuevo y bandas, se generan las imágenes en `generado/`, se guarda el borrador y se envía a Telegram.

### Bot de Telegram (revisión y publicación en X)

Arranca el bot (en otra terminal o en segundo plano) para poder aprobar desde Telegram:

```bash
python bot/bot.py
```

Comandos del bot:

- **/ver** – Ver el borrador pendiente.
- **/publicar_x** – Publicar en X el borrador actual (texto + imagen).
- **/cancelar** – Borrar el borrador pendiente.

### Programar revisión los lunes (8h, 9h, 10h)

En macOS/Linux, con `cron`:

```bash
crontab -e
```

Añade (ajusta la ruta si cambias de carpeta):

```
0 8,9,10 * * 1 cd "/Applications/Auto AAH RRSS" && ./venv/bin/python main.py
```

O usando el script: `chmod +x ejecutar_revision.sh` y en crontab:

```
0 8,9,10 * * 1 "/Applications/Auto AAH RRSS/ejecutar_revision.sh"
```

Si usas `launchd` en macOS, puedes crear un plist que ejecute `main.py` a esas horas los lunes.

## Ejecutar en GitHub Actions (sin depender del Mac)

Hay dos workflows en `.github/workflows/` que sustituyen al cron y al bot encendido:

| Workflow | Cuándo | Qué hace |
|---|---|---|
| `revision-lunes.yml` | Lunes 6, 7, 8 y 9 h UTC (8-10 h Madrid en invierno y verano) y a mano | `python main.py`: RSS, imágenes, copy y borrador a Telegram |
| `telegram-aprobar.yml` | Cada 10 min de 6 a 22 h UTC y a mano | `python bot/procesar_telegram.py`: lee los comandos del bot y publica |

El borrador, las imágenes y la lista de episodios ya procesados se guardan en la rama
`bot-estado` (la crea el primer workflow que se ejecute), porque cada ejecución empieza de cero.

Comandos del bot: `/ver`, `/publicar_x`, `/publicar_instagram`, `/publicar_tiktok`,
`/cancelar` y `/bandas Banda 1, Banda 2` (para un episodio cuyas bandas no salen del RSS).
La respuesta llega en la siguiente pasada, normalmente en 10-15 minutos. Para no esperar,
en la pestaña *Actions* pulsa *Run workflow* en "Aprobar desde Telegram".
Cada red se publica una sola vez por borrador, aunque repitas el comando.

### Secretos (Settings > Secrets and variables > Actions > Secrets)

- Obligatorios: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- X: `TWITTER_API_KEY`, `TWITTER_API_SECRET`, `TWITTER_ACCESS_TOKEN`, `TWITTER_ACCESS_TOKEN_SECRET` (y `TWITTER_BEARER_TOKEN`, que hoy no se usa)
- Instagram: `META_ACCESS_TOKEN`, `INSTAGRAM_BUSINESS_ID` (y `META_PAGE_ID`, que hoy no se usa)
- TikTok: `TIKTOK_ACCESS_TOKEN`, `TIKTOK_OPEN_ID`
- Opcional: `GROQ_API_KEY` (copy con IA)

Variables opcionales (pestaña *Variables*): `RSS_URL`, `LINK_BIO`, `LINK_X`. Si no existen se usan los valores por defecto de `config.py`.

### Antes de activarlo

- Apaga el cron y el `bot/bot.py` del Mac: Telegram entrega cada mensaje a un solo lector.
- El repo es público, así que la rama `bot-estado` (borrador e imágenes) también se ve. No contiene claves.
- GitHub pausa los workflows programados de un repo público tras 60 días sin actividad; los commits semanales en `bot-estado` deberían evitarlo, pero si se para, actívalo en *Actions*.

## Instagram y TikTok

- **Imágenes** (post + variantes para story): en `generado/` (por ejemplo `aah_episodio_abajo.png`, `aah_episodio_arriba.png`).
- **Textos y hashtags**: se envían en el mensaje de Telegram.
- La sintonía del programa (*Blue Lining, white trenchcoat* – Mando Diao) puedes añadirla al subir la Story/Reel manualmente; el script no incluye audio por defecto para evitar temas de derechos.
- **Vídeo vertical 9:16** (TikTok y Reels): `main.py` genera `generado/aah_video_vertical.mp4` (1080x1920, 10 s, H.264 + AAC) con estilo *cinta de casete*: el casete entra con el título del episodio escrito a rotulador, las bobinas giran y el tracklist aparece canción a canción. Se envía por Telegram junto al borrador. Lleva una pista de audio en silencio para que añadas la sintonía o un sonido de la plataforma al subirlo.
  - **Con voz** (si hay `ELEVENLABS_API_KEY` en `.env`): una voz de ElevenLabs (Marcos por defecto) saluda y nombra cada banda; tras cada nombre suena un fragmento de su canción (de `canciones/<episodio>/`, ver `canciones/LEEME.md`; si falta, la preescucha de iTunes), el tracklist avanza a ese ritmo y el avatar de un presentador (`assets/avatares/`) mueve la boca con la voz. Dura lo que la locución (~35 s). Gasta unos 230 caracteres de ElevenLabs por vídeo (el plan gratis da 10.000 al mes).
  - Generarlo a mano: `python -m src.video_gen "A Altas Horas 6x12 - Temples y más" "Temples - Jet Stream Heart" "Tigercub - Fall In Fall Out"`.
  - Necesita ffmpeg: viene con `imageio-ffmpeg` (en `requirements.txt`); si no, usa el del sistema (`brew install ffmpeg`).
  - De momento `/publicar_tiktok` y `/publicar_instagram` siguen publicando la imagen; el vídeo se sube a mano.

## Estructura

- `main.py` – Flujo: RSS → bandas → imagen → vídeo 9:16 → copy → Telegram.
- `config.py` – Variables de entorno.
- `src/rss.py` – Lectura del feed y extracción de bandas.
- `src/image_gen.py` – Variantes logo + título.
- `src/video_gen.py` – Vídeo vertical 9:16 (TikTok/Reels) estilo cinta de casete con el tracklist.
- `src/copy_gen.py` – Textos y hashtags (plantilla + opcional Groq).
- `src/telegram_send.py` – Envío del borrador por Telegram.
- `src/twitter_post.py` – Publicación en X.
- `src/estado_borrador.py` – Guardar/cargar borrador para el bot.
- `bot/bot.py` – Bot de Telegram (comandos /ver, /publicar_x, /cancelar).
- `generado/` – Imágenes y borrador actual (creado al ejecutar).

## Sin presupuesto

Todo lo que usa el proyecto tiene plan gratuito: Python, feedparser, Pillow, Telegram Bot API, Twitter API (nivel free), Groq (free tier). Instagram y TikTok se apoyan en assets generados y publicación manual hasta que conectes sus APIs si lo deseas.
