#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export WINEPREFIX="$PWD/build/wineprefix" WINEDEBUG=-all
exec wine "$@"
