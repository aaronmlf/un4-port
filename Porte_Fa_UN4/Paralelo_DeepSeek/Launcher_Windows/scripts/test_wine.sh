#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export PYTHONUTF8=1
scripts/wine.sh C:/Python312/python.exe -B tests/wine_check.py "$@"
