#!/usr/bin/env bash
# Guarda el estado del bot (borrador, imágenes, episodios ya procesados) en una
# rama aparte del repo, porque cada ejecución de GitHub Actions empieza de cero.
#
#   scripts/estado.sh bajar   -> deja la rama de estado en la carpeta $ESTADO_DIR
#   scripts/estado.sh subir   -> guarda los cambios de $ESTADO_DIR en la rama
set -euo pipefail

RAMA="${ESTADO_RAMA:-bot-estado}"
DIR="${ESTADO_DIR:-estado}"

case "${1:-}" in
  bajar)
    if git ls-remote --exit-code --heads origin "$RAMA" >/dev/null 2>&1; then
      git fetch --depth=1 origin "$RAMA"
      git worktree add --detach "$DIR" FETCH_HEAD
    else
      echo "La rama $RAMA no existe todavía: se creará al guardar."
      git worktree add --detach "$DIR"
      (cd "$DIR" && git checkout -q --orphan "$RAMA" && git rm -rfq . && git clean -fdq)
    fi
    mkdir -p "$DIR/generado"
    ;;
  subir)
    cd "$DIR"
    git add -A
    if git diff --cached --quiet; then
      echo "Estado sin cambios."
      exit 0
    fi
    git -c user.name="github-actions[bot]" \
        -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
        commit -qm "Estado del bot: ${GITHUB_WORKFLOW:-local} $(date -u +%FT%TZ)"
    git push -q origin "HEAD:refs/heads/$RAMA"
    echo "Estado guardado en la rama $RAMA."
    ;;
  *)
    echo "Uso: $0 bajar|subir" >&2
    exit 2
    ;;
esac
