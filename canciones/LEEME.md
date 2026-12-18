# Canciones del episodio

Las canciones de cada programa, para los fragmentos del vídeo vertical (TikTok / Reels).
**No se suben a este repositorio** (es público). Viven en el repositorio **privado**
`MrChorusman/AAH-canciones` y el automatismo las copia aquí, en `canciones/`, al ejecutarse.

## Cómo subir las de cada semana

En https://github.com/MrChorusman/AAH-canciones → *Add file* → *Upload files*, arrastra las
canciones a una carpeta con el número del episodio, tal y como sale en el título:

```
6x12/Temples - Jet Stream Heart.mp3
6x12/Tigercub - Fall In Fall Out.m4a
```

- El nombre del archivo tiene que incluir el nombre de la banda (lo ideal: `Banda - Canción`).
- Vale cualquier formato de audio (mp3, m4a, wav, flac, aiff…). Máximo 100 MB por archivo en GitHub.
- De cada canción se coge solo el tramo con más energía (normalmente el estribillo).
- Si una canción no está, se intenta con la preescucha de iTunes; si tampoco, esa banda sale sin música.
- Los episodios viejos se pueden borrar cuando quieras: solo se usa el de esa semana.

## Configuración (una vez)

1. Crear el repositorio privado `AAH-canciones` en GitHub.
2. Crear un token *fine-grained* (GitHub → Settings → Developer settings → Fine-grained tokens)
   con acceso **solo** a `AAH-canciones` y permiso *Contents: Read-only*.
3. En `Auto-AAH-RRSS` → Settings → Secrets and variables → Actions, añadir los secretos
   `CANCIONES_TOKEN` (el token) y `ELEVENLABS_API_KEY`.
4. En `.github/workflows/revision-lunes.yml`, añadir `ELEVENLABS_API_KEY: ${{ secrets.ELEVENLABS_API_KEY }}`
   al bloque `env` y este paso justo antes de "Revisar RSS y mandar borrador":

```yaml
      - name: Bajar canciones (repositorio privado)
        uses: actions/checkout@v5
        continue-on-error: true   # sin canciones, el vídeo usa iTunes o sale sin música
        with:
          repository: MrChorusman/AAH-canciones
          token: ${{ secrets.CANCIONES_TOKEN }}
          path: canciones
          fetch-depth: 1
```

## En local (Mac)

Si ejecutas `main.py` en tu ordenador, basta con dejar las canciones en `canciones/<episodio>/`
dentro de esta carpeta, o poner otra ruta en `CANCIONES_DIR` en el `.env`.

## Formato que entiende el automatismo

- Carpeta por episodio con el número en el nombre: `15x08/` o `AAH - 15x08/`.
- Archivos con el formato del programa: `01a..Lvpo 2 T - CQ Wrestling - Pacifico.mp3`
  (orden, presentador, `Banda - Canción`). También vale `Banda - Canción.mp3`.
- Si la carpeta existe, su orden manda en el tracklist del vídeo (hasta 7 canciones).
- Un archivo con `INTRO` o `sintonía` en el nombre se usa como sintonía al arrancar el vídeo.
