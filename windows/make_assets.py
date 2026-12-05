"""Prépare les ressources nécessaires au build de NetGrab.exe.

- Convertit docs/logo.png en icône Windows (.ico) et logo 96 px.
- Télécharge FFmpeg (build statique Windows x64) si absent et extrait
  ffmpeg.exe + ffprobe.exe dans ffmpeg/bin/.
"""
from __future__ import annotations

import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
FFMPEG_BIN = ROOT / "ffmpeg" / "bin"
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def make_icons() -> None:
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Pillow est requis : pip install -r requirements-build.txt")
    source = ROOT.parent / "docs" / "logo.png"
    if not source.is_file():
        sys.exit(f"Logo introuvable : {source}")
    ASSETS.mkdir(exist_ok=True)
    image = Image.open(source).convert("RGBA")
    image.save(ASSETS / "netgrab.ico", sizes=ICON_SIZES)
    image.resize((96, 96), Image.LANCZOS).save(ASSETS / "logo-96.png")
    print(f"Icônes générées dans {ASSETS}")


def ensure_ffmpeg() -> None:
    expected = [FFMPEG_BIN / "ffmpeg.exe", FFMPEG_BIN / "ffprobe.exe"]
    if all(path.is_file() for path in expected):
        print("FFmpeg déjà présent.")
        return
    FFMPEG_BIN.mkdir(parents=True, exist_ok=True)
    archive = ROOT / "ffmpeg-download.zip"
    if not archive.is_file():
        print("Téléchargement de FFmpeg (une seule fois, ~100 Mo)…")
        request = urllib.request.Request(FFMPEG_URL, headers={"User-Agent": "NetGrab-build"})
        with urllib.request.urlopen(request, timeout=120) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
    print("Extraction de ffmpeg.exe et ffprobe.exe…")
    with zipfile.ZipFile(archive) as bundle:
        found = set()
        for member in bundle.namelist():
            normalized = member.replace("\\", "/")
            name = normalized.rsplit("/", 1)[-1].lower()
            if name in ("ffmpeg.exe", "ffprobe.exe") and "/bin/" in normalized:
                with bundle.open(member) as src, (FFMPEG_BIN / name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                found.add(name)
    archive.unlink(missing_ok=True)
    missing = {"ffmpeg.exe", "ffprobe.exe"} - found
    if missing:
        sys.exit(f"Extraction incomplète : {', '.join(sorted(missing))}")
    print(f"FFmpeg prêt dans {FFMPEG_BIN}")


def main() -> None:
    make_icons()
    ensure_ffmpeg()


if __name__ == "__main__":
    main()
