#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$(readlink -f -- "$0")")"

if ! command -v python3 >/dev/null 2>&1; then
    printf 'Błąd: nie znaleziono Python 3. Zainstaluj go i uruchom ponownie.\n' >&2
    exit 1
fi

exec python3 app.py
