# Auto AAH RRSS

Automatización **gratuita** para publicar en **X**, **Instagram** y **TikTok** cuando sale un nuevo episodio de **A Altas Horas** (Ivoox). Incluye revisión previa por Telegram.

## Qué hace

1. **Lunes 8:00, 9:00 y 10:00** (o cuando ejecutes el script): consulta el feed RSS del podcast.
2. Si hay **episodio nuevo**:
   - Extrae **bandas** de la descripción del episodio.
   - Si no hay bandas → te avisa por **Telegram** y **bloquea** hasta que confirmes (respondiendo con la lista).
   - Si hay bandas → genera **variantes de imagen** (logo + título) y **textos** por red (X, Instagram, TikTok) con tono cercano/irónico y “enlace en bio”.
3. Te envía el **borrador a Telegram** (imagen + textos + hashtags).
4. Tú **revisas** y, cuando quieras, usas el bot: **/publicar_x**, **/publicar_instagram** o **/publicar_tiktok**.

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
- **/publicar_instagram** – Publicar en Instagram (feed).
- **/publicar_tiktok** – Publicar en TikTok (foto).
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

## Bandas etiquetadas

Los textos de cada red nombran las bandas del episodio y las etiquetan con su @ de esa red.
Los usuarios se guardan en `cuentas_bandas.json` (nombre de la banda tal como sale en Ivoox -> usuario en
`x`, `instagram` y `tiktok`, sin @). Si falta alguno, la banda se escribe sin etiquetar y el borrador de
Telegram avisa de cuáles faltan.

## Instagram y TikTok

Las dos APIs descargan la imagen desde una URL pública. El bot la convierte a JPEG (máx. 1080 px),
la sube con la API de GitHub a `docs/media/` de este repo y espera a que **GitHub Pages** la sirva en
`https://mrchorusman.github.io/Auto-AAH-RRSS/media/...` (suele tardar 30-90 s). Ese prefijo es el
verificado en TikTok Developers (URL properties), requisito de `PULL_FROM_URL`.

Configuración en `.env`:

- `GITHUB_TOKEN`: token *fine-grained* con acceso solo a este repo y permiso **Contents: Read and write**.
- GitHub Pages activo sobre la rama `main`, carpeta `/docs`.
- Instagram: `META_ACCESS_TOKEN`, `INSTAGRAM_BUSINESS_ID`, `META_PAGE_ID`, `META_APP_ID`, `META_APP_SECRET`.
- TikTok: `TIKTOK_ACCESS_TOKEN` (scope `video.publish`). Mientras la app no pase la auditoría de TikTok,
  las publicaciones salen en privado (`SELF_ONLY`).

### Token de Meta

Un token de usuario de Meta caduca a los ~60 días. Con `META_APP_ID` y `META_APP_SECRET` en `.env`:

```bash
python renovar_token_meta.py --pagina   # guarda un token de página que no caduca (recomendado, una vez)
python renovar_token_meta.py            # ver estado / renovar el token de usuario
```

El token se guarda en `.meta_token.json` (fuera de git). Además, antes de cada publicación en Instagram
se comprueba el token y, si es de usuario y le quedan menos de 15 días, se renueva solo.

## Estructura

- `main.py` – Flujo: RSS → bandas → imagen → copy → Telegram.
- `config.py` – Variables de entorno.
- `src/rss.py` – Lectura del feed y extracción de bandas.
- `src/image_gen.py` – Variantes logo + título.
- `src/copy_gen.py` – Textos y hashtags (plantilla + opcional Groq), con las bandas etiquetadas.
- `cuentas_bandas.json` – Usuario de cada banda en X, Instagram y TikTok.
- `src/telegram_send.py` – Envío del borrador por Telegram.
- `src/twitter_post.py` – Publicación en X (devuelve el motivo del error).
- `src/instagram_post.py`, `src/tiktok_post.py` – Publicación en Instagram y TikTok.
- `src/github_pages.py` – Publica la imagen en GitHub Pages para Instagram/TikTok.
- `src/meta_token.py`, `renovar_token_meta.py` – Comprobación y renovación del token de Meta.
- `src/estado_borrador.py` – Guardar/cargar borrador para el bot.
- `bot/bot.py` – Bot de Telegram (comandos /ver, /publicar_x, /publicar_instagram, /publicar_tiktok, /cancelar).
- `generado/` – Imágenes y borrador actual (creado al ejecutar).

## Sin presupuesto

Todo lo que usa el proyecto tiene plan gratuito: Python, feedparser, Pillow, Telegram Bot API, Twitter API (nivel free), Groq (free tier).
