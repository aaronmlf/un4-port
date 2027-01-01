#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ -e dependencias/usr/lib/libtk8.6.so ]]; then
    export LD_LIBRARY_PATH="$PWD/dependencias/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export TK_LIBRARY="$PWD/dependencias/usr/lib/tk8.6"
fi
exec python3 -B colecao.py "$@"
