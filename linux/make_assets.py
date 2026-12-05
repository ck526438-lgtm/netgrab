"""Prépare les ressources du build Linux : icônes PNG et FFmpeg statique.

- Convertit docs/logo.png en logo 96 px, logo 256 px et icône d'application.
- Télécharge un FFmpeg statique amd64 et extrait ffmpeg + ffprobe dans ffmpeg/bin/.
"""
from __future__ import annotations

import os
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
FFMPEG_BIN = ROOT / "ffmpeg" / "bin"
FFMPEG_URLS = [
    "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz",
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz",
]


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
    image.resize((96, 96), Image.LANCZOS).save(ASSETS / "logo-96.png")
    image.resize((256, 256), Image.LANCZOS).save(ASSETS / "logo-256.png")
    image.resize((256, 256), Image.LANCZOS).save(ASSETS / "netgrab.png")
    print(f"Icônes générées dans {ASSETS}")


def download(url: str, target: Path) -> None:
    print(f"Téléchargement de FFmpeg : {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "NetGrab-build"})
    with urllib.request.urlopen(request, timeout=180) as response, target.open("wb") as out:
        shutil.copyfileobj(response, out)


def ensure_ffmpeg() -> None:
    expected = [FFMPEG_BIN / "ffmpeg", FFMPEG_BIN / "ffprobe"]
    if all(path.is_file() for path in expected):
        print("FFmpeg déjà présent.")
        return
    FFMPEG_BIN.mkdir(parents=True, exist_ok=True)
    archive = ROOT / "ffmpeg-download.tar.xz"
    last_error: Exception | None = None
    if not archive.is_file():
        for url in FFMPEG_URLS:
            try:
                download(url, archive)
                last_error = None
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                print(f"Échec : {exc}")
        if last_error:
            sys.exit(f"Téléchargement de FFmpeg impossible : {last_error}")
    print("Extraction de ffmpeg et ffprobe…")
    found: set[str] = set()
    with tarfile.open(archive, "r:xz") as bundle:
        for member in bundle.getmembers():
            if not member.isfile():
                continue
            name = Path(member.name).name
            if name not in ("ffmpeg", "ffprobe"):
                continue
            source = bundle.extractfile(member)
            if source is None:
                continue
            target = FFMPEG_BIN / name
            with source, target.open("wb") as out:
                shutil.copyfileobj(source, out)
            os.chmod(target, 0o755)
            found.add(name)
    archive.unlink(missing_ok=True)
    missing = {"ffmpeg", "ffprobe"} - found
    if missing:
        sys.exit(f"Extraction incomplète : {', '.join(sorted(missing))}")
    print(f"FFmpeg prêt dans {FFMPEG_BIN}")


def main() -> None:
    make_icons()
    ensure_ffmpeg()


if __name__ == "__main__":
    main()
