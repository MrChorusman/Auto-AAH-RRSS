# Canciones del episodio

Aquí van las canciones de cada programa para los fragmentos del vídeo vertical (TikTok / Reels).
**Esta carpeta no se sube a GitHub** (el repositorio es público): solo existe en el ordenador donde corre el automatismo.

Una subcarpeta por episodio, con el número como sale en el título:

```
canciones/
  6x12/
    Temples - Jet Stream Heart.mp3
    Tigercub - Fall In Fall Out.m4a
```

- El nombre del archivo tiene que incluir el nombre de la banda (lo ideal: `Banda - Canción`).
- Vale cualquier formato de audio (mp3, m4a, wav, flac, aiff…).
- De cada canción se coge automáticamente el tramo con más energía (normalmente el estribillo).
- Si una canción no está, se intenta con la preescucha de iTunes; si tampoco, esa banda sale sin música.
- Para usar otra carpeta (iCloud, Drive…), pon su ruta en `CANCIONES_DIR` en el `.env`.
