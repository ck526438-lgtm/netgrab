#!/usr/bin/env bash
# Compile NetGrab pour Linux/Kali (paquet .deb + archive portable).
# Prérequis : python3, python3-venv, python3-tk, dpkg
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 est requis : sudo apt install python3 python3-venv python3-tk" >&2
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Création de l'environnement Python…"
    python3 -m venv .venv
fi

echo "Installation des dépendances…"
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-build.txt

echo "Préparation de l'icône et de FFmpeg…"
.venv/bin/python make_assets.py

echo "Compilation de NetGrab (patiente quelques minutes)…"
rm -rf build dist
.venv/bin/python -m PyInstaller --noconfirm --clean netgrab.spec

echo "Création du paquet Debian…"
bash make_deb.sh

echo "Création de l'archive portable…"
tar -czf dist/NetGrab-Linux-x86_64.tar.gz -C dist NetGrab

echo
echo "============================================"
echo "  Terminé !"
echo "  Paquet   : linux/dist/netgrab_*_amd64.deb"
echo "  Portable : linux/dist/NetGrab-Linux-x86_64.tar.gz"
echo "============================================"
