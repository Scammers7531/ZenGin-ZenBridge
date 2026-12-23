#!/usr/bin/env bash
# Powtarzalne pobranie ZenKit w pinowanej rewizji, inicjalizacja podmodułów
# i nałożenie łatek z patches/zenkit/. Wynik trafia do reference/ZenKit (ignorowane przez Git).
# Użycie: scripts/fetch-zenkit.sh [katalog_docelowy]
set -euo pipefail

ZENKIT_URL="https://github.com/GothicKit/ZenKit.git"
ZENKIT_COMMIT="b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89"
# Drzewo git po nałożeniu wszystkich łatek patches/zenkit/*.patch (0001–0018). Przy każdej zmianie łatek
# trzeba je przeliczyć (kolejne git apply --cached na ZENKIT_COMMIT) i wpisać tutaj; kontrola poniżej zostaje.
ZENKIT_TREE_WITH_PATCHES="39929cc0dd7b2344d40380492bfa56eec4541ae5"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:-$ROOT/reference/ZenKit}"

if [ ! -d "$DEST/.git" ]; then
  mkdir -p "$(dirname "$DEST")"
  git clone --quiet "$ZENKIT_URL" "$DEST"
fi

cd "$DEST"
git fetch --quiet origin
git checkout --quiet --force "$ZENKIT_COMMIT"
git clean -fdq -e build
git submodule update --init --recursive --quiet

# Łatki nakładamy na czystym drzewie: idempotencja przez porównanie drzewa z oczekiwanym.
if [ "$(git rev-parse "$ZENKIT_COMMIT^{tree}")" != "$ZENKIT_TREE_WITH_PATCHES" ]; then
  git checkout --quiet --force "$ZENKIT_COMMIT"
  git -c user.email=zenbridge@localhost -c user.name=zenbridge-fetch \
      am --quiet "$ROOT"/patches/zenkit/*.patch
fi

TREE="$(git rev-parse HEAD^{tree})"
if [ "$TREE" != "$ZENKIT_TREE_WITH_PATCHES" ]; then
  echo "Nieoczekiwane drzewo po nałożeniu łatek: $TREE" >&2
  exit 1
fi
echo "ZenKit gotowy: $DEST (commit $ZENKIT_COMMIT + patches/zenkit, drzewo $TREE)"
