#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export PYTHONUTF8=1
scripts/wine.sh C:/Python312/python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name Colecao --paths ../.. --paths ../../.. --paths ../../Laboratorio60 --distpath build/frozen --workpath build/freeze --specpath build app/launcher.py
cp -r build/frozen/Colecao/. build/package/UN4/
