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
    (str(ROOT / "ffmpeg" / "bin" / "ffmpeg"), "bin"),
    (str(ROOT / "ffmpeg" / "bin" / "ffprobe"), "bin"),
] + ejs_binaries

# Runtime JavaScript facultatif (utile pour YouTube si présent)
runtime = ROOT / "runtime" / "deno"
if runtime.is_file():
    binaries.append((str(runtime), "bin"))

datas = [
    (str(ROOT / "assets" / "logo-96.png"), "assets"),
    (str(ROOT / "assets" / "logo-256.png"), "assets"),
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

# Par défaut : distribution en dossier (démarrage immédiat).
# NETGRAB_ONEFILE=1 produit un binaire unique, plus lent à chaque lancement.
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
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name="NetGrab",
    )
