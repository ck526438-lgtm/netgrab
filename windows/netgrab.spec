# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = Path(SPECPATH)
APP = ROOT.parent / "desktop" / "netgrab_app.py"

hiddenimports = [name for name in collect_submodules("yt_dlp") if not name.startswith("yt_dlp.test")]
extra_datas = []

# Composants JavaScript de YouTube (yt-dlp-ejs), si installés
try:
    ejs_datas, ejs_binaries, ejs_hidden = collect_all("yt_dlp_ejs")
    extra_datas += ejs_datas
    hiddenimports += ejs_hidden
except Exception:
    ejs_binaries = []

binaries = [
    (str(ROOT / "ffmpeg" / "bin" / "ffmpeg.exe"), "bin"),
    (str(ROOT / "ffmpeg" / "bin" / "ffprobe.exe"), "bin"),
] + ejs_binaries

# Runtime JavaScript facultatif (utile pour YouTube si présent)
for runtime in ("node.exe", "deno.exe"):
    candidate = ROOT / "runtime" / runtime
    if candidate.is_file():
        binaries.append((str(candidate), "bin"))

datas = [
    (str(ROOT / "assets" / "netgrab.ico"), "assets"),
    (str(ROOT / "assets" / "logo-96.png"), "assets"),
] + extra_datas

a = Analysis(
    [str(APP)],
    pathex=[str(APP.parent)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest", "yt_dlp.test"],
    noarchive=False,
)

pyz = PYZ(a.pure)

# Par défaut : distribution en dossier (démarrage immédiat, FFmpeg extrait une seule fois
# à la compilation). NETGRAB_ONEFILE=1 produit un exe unique, plus lent à chaque lancement.
if os.environ.get("NETGRAB_ONEFILE") == "1":
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="NetGrab",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        icon=str(ROOT / "assets" / "netgrab.ico"),
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="NetGrab",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        icon=str(ROOT / "assets" / "netgrab.ico"),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name="NetGrab",
    )
