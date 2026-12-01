#!/usr/bin/env bash
# Calcula el próximo tag semántico y lo expone como salida del job.
#
# Reglas:
#   - Pull request: versión efímera `pr-<sha>`, sin publicar imágenes.
#   - Rama que no es main: versión efímera `dev-<sha>`, sin tag.
#   - Commit ya tagueado: reutiliza ese tag.
#   - Primer release (sin tags): usa el archivo VERSION.
#   - Resto: incrementa según BUMP o el mensaje del commit.
set -euo pipefail

evento="${GITHUB_EVENT_NAME:-}"
tipo_ref="${GITHUB_REF_TYPE:-}"
rama="${GITHUB_REF_NAME:-}"
sha="${GITHUB_SHA:-$(git rev-parse HEAD)}"

git fetch --tags --force >/dev/null 2>&1 || true

if [[ "$evento" == "pull_request" ]]; then
  version="pr-${sha:0:7}"
  tag_needed=false
  push_images=false
elif [[ "$tipo_ref" == "branch" && "$rama" != "main" ]]; then
  version="dev-${sha:0:7}"
  tag_needed=false
  push_images=false
else
  tag_actual="$(git tag --points-at HEAD --list 'v[0-9]*' --sort=-v:refname | head -n1 || true)"

  if [[ -n "$tag_actual" ]]; then
    version="$tag_actual"
    tag_needed=false
    push_images=true
  elif [[ "$tipo_ref" == "tag" ]]; then
    version="$rama"
    tag_needed=false
    push_images=true
  else
    ultimo_tag="$(git tag --list 'v[0-9]*' --sort=-v:refname | head -n1 || true)"

    if [[ -z "$ultimo_tag" ]]; then
      if [[ ! -f VERSION ]]; then
        echo "No hay tags y falta el archivo VERSION." >&2
        exit 1
      fi
      version="v$(tr -d '[:space:]' < VERSION)"
      tag_needed=true
      push_images=true
    else
      base="${ultimo_tag#v}"
      base="${base%%-*}"
      base="${base%%+*}"
      IFS=. read -r major minor patch <<< "$base"
      major="${major:-0}"
      minor="${minor:-0}"
      patch="${patch:-0}"

      if [[ -n "${BUMP:-}" ]]; then
        incremento="$BUMP"
      else
        mensaje="$(git log -1 --pretty=%B)"
        if grep -qiE 'BREAKING[ -]CHANGE|^[a-z]+[[:space:]]*(\(.+\))?[[:space:]]*!:' <<< "$mensaje"; then
          incremento="major"
        elif grep -qiE '^feat[[:space:]]*(\(.+\))?[[:space:]]*!?:' <<< "$mensaje"; then
          incremento="minor"
        else
          incremento="patch"
        fi
      fi

      case "$incremento" in
        major)
          major=$((major + 1))
          minor=0
          patch=0
          ;;
        minor)
          minor=$((minor + 1))
          patch=0
          ;;
        patch)
          patch=$((patch + 1))
          ;;
        *)
          echo "Tipo de incremento inválido: $incremento" >&2
          exit 1
          ;;
      esac

      version="v${major}.${minor}.${patch}"
      while git rev-parse -q --verify "refs/tags/$version" >/dev/null; do
        patch=$((patch + 1))
        version="v${major}.${minor}.${patch}"
      done

      tag_needed=true
      push_images=true
    fi
  fi
fi

{
  echo "version=$version"
  echo "tag_needed=$tag_needed"
  echo "push_images=$push_images"
} >> "${GITHUB_OUTPUT:?GITHUB_OUTPUT no está definido}"

echo "Versión calculada: $version (tag_needed=$tag_needed, push_images=$push_images)"
