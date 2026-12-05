"""NetGrab pour Windows — télécharge des chansons (MP3) ou des vidéos (MP4) depuis un lien.

Application de bureau autonome : interface Tkinter, moteur yt-dlp, FFmpeg embarqué.
Aucun serveur, aucun navigateur : tout se passe sur le PC.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

import yt_dlp
from yt_dlp.utils import DownloadCancelled

APP_NAME = "NetGrab"
VERSION = "1.0.0"

BG = "#020403"
PANEL = "#0a120c"
PANEL_2 = "#0f1b12"
LINE = "#17361f"
GREEN = "#00e639"
GREEN_DIM = "#0a7a25"
TEXT = "#d6ffd9"
DIM = "#7fb089"
RED = "#ff3b3b"
MONO = "Consolas" if os.name == "nt" else "DejaVu Sans Mono"

MP3_CHOICES = [("320 kbit/s", "320"), ("192 kbit/s", "192"), ("128 kbit/s", "128")]
VIDEO_CHOICES = [("Meilleure qualité", "best"), ("1080p", "1080"), ("720p", "720"), ("480p", "480")]
COOKIES_CHOICES = ["Aucun", "Chrome", "Edge", "Firefox"]
URL_RE = re.compile(r"https?://\S+")
TEMP_DIR_NAME = ".netgrab-tmp"


# ------------------------------------------------------------------ chemins
def app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def exe_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def config_path() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / APP_NAME / "config.json"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_NAME.lower() / "config.json"


def find_ffmpeg() -> str | None:
    names = ["ffmpeg.exe", "ffmpeg"]
    folders = [app_base_dir() / "bin", exe_dir() / "bin"]
    if not getattr(sys, "frozen", False):
        folders.append(Path(__file__).resolve().parent / "ffmpeg" / "bin")
    for folder in folders:
        for name in names:
            candidate = folder / name
            if candidate.is_file():
                return str(candidate)
    return shutil.which("ffmpeg")


def find_js_runtime() -> tuple[str, str] | None:
    """Runtime JavaScript facultatif (deno/node) posé dans bin/ ou installé sur le PC."""
    for name in ("deno", "node"):
        exe = name + (".exe" if os.name == "nt" else "")
        for folder in (app_base_dir() / "bin", exe_dir() / "bin"):
            candidate = folder / exe
            if candidate.is_file():
                return name, str(candidate)
        found = shutil.which(name)
        if found:
            return name, found
    return None


def add_bundled_runtimes_to_path() -> None:
    """Un runtime JS (node.exe/deno.exe) placé dans bin/ est utilisé par yt-dlp."""
    bin_dir = app_base_dir() / "bin"
    if bin_dir.is_dir():
        os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")


def default_folder() -> str:
    home = Path.home()
    for name in ("Music", "Musique", "Downloads", "Téléchargements"):
        candidate = home / name
        if candidate.is_dir():
            return str(candidate / APP_NAME)
    return str(home / "Downloads" / APP_NAME)


def load_config() -> dict:
    defaults = {
        "folder": default_folder(),
        "mode": "mp3",
        "mp3_bitrate": "192",
        "video_quality": "best",
        "cookies": "Aucun",
    }
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            defaults.update({k: v for k, v in data.items() if k in defaults})
    except (OSError, ValueError):
        pass
    return defaults


def save_config(cfg: dict) -> None:
    try:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ utilitaires
def extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for match in URL_RE.finditer(text or ""):
        url = match.group(0).rstrip('.,;:)]}>"\'')
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def is_valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.hostname) and len(url) <= 2000


def friendly(err: BaseException) -> str:
    msg = str(err).replace("ERROR: ", "").strip()
    low = msg.lower()
    if "unsupported url" in low:
        return "Ce site n'est pas pris en charge."
    if "sign in" in low or "login required" in low or "not a bot" in low or "cookies" in low:
        return "YouTube demande une connexion : essaie l'option « Cookies » (Chrome/Edge/Firefox)."
    if "private" in low:
        return "Cette vidéo est privée."
    if "unavailable" in low or "removed" in low or "404" in low:
        return "Vidéo introuvable ou supprimée."
    if "timed out" in low or "unable to download webpage" in low or "connection" in low:
        return "Le site ne répond pas. Vérifie ta connexion et réessaie."
    if "ffmpeg" in low:
        return "FFmpeg est introuvable : réinstalle NetGrab."
    if "no space" in low:
        return "Le disque est plein."
    return msg[:300] or "Erreur inconnue."


def human_size(value: float | None) -> str:
    if not value:
        return ""
    for unit in ("o", "Ko", "Mo", "Go"):
        if value < 1024 or unit == "Go":
            return f"{value:.0f} {unit}" if unit == "o" else f"{value:.1f} {unit}"
        value /= 1024
    return ""


def human_eta(seconds: float | None) -> str:
    if seconds is None:
        return ""
    seconds = int(seconds)
    return f"{seconds // 60} min {seconds % 60:02d} s" if seconds >= 60 else f"{seconds} s"


# ------------------------------------------------------------------ moteur
class DownloadJob:
    def __init__(self, urls: list[str], folder: Path, mode: str, quality: str, cookies: str):
        self.urls = urls
        self.folder = Path(folder).resolve()
        self.mode = mode            # "mp3" ou "mp4"
        self.quality = quality      # 128/192/320 pour MP3, best/1080/720/480 pour MP4
        self.cookies = cookies
        self.events: queue.Queue = queue.Queue()
        self.cancel = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self._parts_done = 0
        self._parts_total = 1
        self._title = ""

    # -------------------------------------------------------------- options
    def _temp_dir(self) -> Path:
        return self.folder / TEMP_DIR_NAME

    def _base_opts(self) -> dict:
        opts = {
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "updatetime": False,
            "windowsfilenames": True,
            "retries": 3,
            "fragment_retries": 3,
            "socket_timeout": 20,
            "cachedir": False,
            "overwrites": False,
            "concurrent_fragment_downloads": 4,
            "outtmpl": {"default": "%(title).120B [%(id)s].%(ext)s"},
            "paths": {"home": str(self.folder), "temp": str(self._temp_dir())},
            "progress_hooks": [self._on_progress],
            "postprocessor_hooks": [self._on_postprocess],
        }
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            opts["ffmpeg_location"] = str(Path(ffmpeg).parent)
        runtime = find_js_runtime()
        if runtime:
            name, path = runtime
            opts["js_runtimes"] = {name: {"path": path}}
        if self.cookies != "Aucun":
            opts["cookiesfrombrowser"] = (self.cookies.lower(), None, None, None)
        if self.mode == "mp3":
            opts["format"] = "ba/b"
            opts["writethumbnail"] = True
            opts["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                 "preferredquality": self.quality},
                {"key": "FFmpegMetadata"},
                {"key": "EmbedThumbnail"},
            ]
        else:
            opts["format"] = "bv*+ba/b"
            cap = None if self.quality == "best" else int(self.quality)
            opts["format_sort"] = ([f"res:{cap}"] if cap else ["res", "fps"]) + [
                "vcodec:h264", "acodec:m4a"]
            opts["merge_output_format"] = "mp4"
            opts["postprocessors"] = [{"key": "FFmpegMetadata"}]
        return opts

    # -------------------------------------------------------------- hooks
    def _on_progress(self, data: dict) -> None:
        if self.cancel.is_set():
            raise DownloadCancelled("annulé")
        info = data.get("info_dict") or {}
        title = info.get("title")
        if title and title != self._title:
            self._title = title
            self.events.put(("title", title))
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            part_pct = (data.get("downloaded_bytes", 0) / total * 100) if total else 0
            self._parts_total = len(info.get("requested_formats") or []) or 1
            pct = (self._parts_done * 100 + part_pct) / self._parts_total
            self.events.put(("progress", min(99.0, pct)))
            speed = data.get("speed")
            eta = data.get("eta")
            detail = " · ".join(part for part in (f"{human_size(speed)}/s" if speed else "",
                                                  f"reste {human_eta(eta)}" if eta is not None else "",
                                                  f"{human_size(total)}" if total else "") if part)
            self.events.put(("stats", detail))
        elif data.get("status") == "finished":
            self._parts_done += 1
            self.events.put(("progress", min(99.0, self._parts_done * 100 / self._parts_total)))

    def _on_postprocess(self, data: dict) -> None:
        if self.cancel.is_set():
            raise DownloadCancelled("annulé")
        if data.get("status") == "started":
            self.events.put(("progress", 99.0))
            processor = data.get("postprocessor") or ""
            if processor == "EmbedThumbnail":
                label = "Intégration de la pochette…"
            elif processor == "FFmpegExtractAudio":
                label = "Conversion en MP3…"
            elif self.mode == "mp4":
                label = "Finalisation du MP4…"
            else:
                label = "Ajout des métadonnées…"
            self.events.put(("phase", label))

    # -------------------------------------------------------------- traitement
    def start(self) -> None:
        self.thread.start()

    def _run(self) -> None:
        ok = 0
        failed = 0
        self.folder.mkdir(parents=True, exist_ok=True)
        opts = self._base_opts()
        total = len(self.urls)
        for index, url in enumerate(self.urls, 1):
            if self.cancel.is_set():
                break
            self._parts_done = 0
            self._parts_total = 1
            self._title = ""
            self.events.put(("item", index, total, url))
            self.events.put(("progress", 0.0))
            self.events.put(("phase", "Analyse du lien…"))
            before = {p.name for p in self.folder.iterdir() if p.is_file()}
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    title = (info or {}).get("title") or ""
                    produced = self._new_file(before, ".mp3" if self.mode == "mp3" else ".mp4")
                    if produced is None and title:
                        produced = self._fallback_file(ydl, info)
                if produced is None:
                    raise RuntimeError("Aucun fichier produit. Vérifie le lien et réessaie.")
                self.events.put(("progress", 100.0))
                self.events.put(("file", str(produced), title))
                ok += 1
            except DownloadCancelled:
                self.events.put(("phase", "Téléchargement annulé."))
                break
            except Exception as exc:  # noqa: BLE001 — yt-dlp lève des erreurs variées
                if self.cancel.is_set():
                    self.events.put(("phase", "Téléchargement annulé."))
                    break
                failed += 1
                self.events.put(("error", friendly(exc)))
            finally:
                shutil.rmtree(self._temp_dir(), ignore_errors=True)
                self._clean_partials()
        self.events.put(("finished", ok, failed, self.cancel.is_set()))

    def _new_file(self, before: set[str], preferred: str | None = None) -> Path | None:
        candidates = []
        for path in self.folder.iterdir():
            if not path.is_file() or path.name in before:
                continue
            if path.suffix.lower() in (".part", ".ytdl", ".tmp", ".webp", ".jpg", ".jpeg", ".png"):
                continue
            candidates.append(path)
        if preferred:
            preferred_files = [p for p in candidates if p.suffix.lower() == preferred]
            candidates = preferred_files or candidates
        return max(candidates, key=lambda p: p.stat().st_size) if candidates else None

    def _fallback_file(self, ydl, info: dict) -> Path | None:
        if not info:
            return None
        try:
            path = Path(ydl.prepare_filename(info))
        except Exception:  # noqa: BLE001
            return None
        candidates = [path, path.with_suffix(".mp3"), path.with_suffix(".mp4")]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return None

    def _clean_partials(self) -> None:
        for pattern in ("*.part", "*.ytdl"):
            for path in self.folder.glob(pattern):
                try:
                    path.unlink()
                except OSError:
                    pass


# ------------------------------------------------------------------ interface
class NetGrabApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_config()
        self.job: DownloadJob | None = None
        self.folder_var = tk.StringVar(value=self.cfg["folder"])
        self.mode_var = tk.StringVar(value=self.cfg["mode"])
        self.quality_var = tk.StringVar(value="")
        self.cookies_var = tk.StringVar(value=self.cfg["cookies"])
        self._build()
        self._on_mode()

    # -------------------------------------------------------------- mise en page
    def _build(self) -> None:
        root = self.root
        root.title(f"{APP_NAME} — Télécharge tes chansons")
        root.configure(bg=BG)
        root.geometry("800x740")
        root.minsize(720, 700)
        if os.name != "nt":
            try:
                root.tk.call("wm", "class", root._w, APP_NAME)
            except tk.TclError:
                pass
        self._set_icon()

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("NetGrab.Horizontal.TProgressbar", troughcolor="#000000", bordercolor=LINE,
                        background=GREEN, lightcolor=GREEN, darkcolor=GREEN_DIM, thickness=16)
        style.configure("NetGrab.TCombobox", fieldbackground="#000000", background=PANEL_2,
                        foreground=TEXT, arrowcolor=GREEN, bordercolor=LINE,
                        lightcolor=LINE, darkcolor=LINE, selectbackground=PANEL_2,
                        selectforeground=GREEN, padding=4)
        style.map("NetGrab.TCombobox",
                  fieldbackground=[("readonly", "#000000")],
                  foreground=[("readonly", TEXT)],
                  background=[("active", PANEL_2)])
        root.option_add("*TCombobox*Listbox.background", PANEL_2)
        root.option_add("*TCombobox*Listbox.foreground", TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", GREEN_DIM)
        root.option_add("*TCombobox*Listbox.selectForeground", "#000000")

        outer = tk.Frame(root, bg=BG, padx=18, pady=12)
        outer.pack(fill="both", expand=True)

        self._header(outer)

        links = self._panel(outer)
        self._label(links, "LIEN(S) — un par ligne")
        self.links = tk.Text(links, height=3, bg="#000000", fg=TEXT, insertbackground=GREEN,
                             relief="flat", highlightthickness=1, highlightbackground=LINE,
                             highlightcolor=GREEN, font=(MONO, 11), wrap="word",
                             padx=10, pady=8)
        self.links.pack(fill="x", pady=(4, 8))
        link_row = tk.Frame(links, bg=PANEL)
        link_row.pack(fill="x")
        self._button(link_row, "Coller", self._paste, side="left")
        self._button(link_row, "Effacer", self._clear_links, side="left", padx=(8, 0))
        self._label(link_row, "YouTube, TikTok, Instagram, Facebook, X…", side="right", dim=True)

        dest = self._panel(outer)
        self._label(dest, "DOSSIER DE DESTINATION")
        dest_row = tk.Frame(dest, bg=PANEL)
        dest_row.pack(fill="x", pady=(4, 0))
        folder_entry = tk.Entry(dest_row, textvariable=self.folder_var, bg="#000000", fg=TEXT,
                                insertbackground=GREEN, relief="flat", highlightthickness=1,
                                highlightbackground=LINE, highlightcolor=GREEN,
                                font=(MONO, 10))
        folder_entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(dest_row, "Choisir…", self._choose_folder)
        self._button(dest_row, "Ouvrir", self._open_folder, padx=(8, 0))

        options = self._panel(outer)
        self._label(options, "FORMAT")
        mode_row = tk.Frame(options, bg=PANEL)
        mode_row.pack(fill="x", pady=(2, 8))
        for text, value in (("MP3 — audio seul", "mp3"), ("MP4 — vidéo", "mp4")):
            radio = tk.Radiobutton(mode_row, text=text, value=value, variable=self.mode_var,
                                   command=self._on_mode, bg=PANEL, fg=TEXT,
                                   activebackground=PANEL, activeforeground=GREEN,
                                   selectcolor="#000000", highlightthickness=0,
                                   font=(MONO, 11))
            radio.pack(side="left", padx=(0, 22))

        quality_row = tk.Frame(options, bg=PANEL)
        quality_row.pack(fill="x",  pady=(2, 8))
        self.quality_label = self._label(quality_row, "QUALITÉ AUDIO", side="left")
        self.quality_box = ttk.Combobox(quality_row, textvariable=self.quality_var, state="readonly",
                                        width=20, style="NetGrab.TCombobox", font=(MONO, 10))
        self.quality_box.pack(side="left", padx=(10, 0))

        cookies_row = tk.Frame(options, bg=PANEL)
        cookies_row.pack(fill="x")
        self._label(cookies_row, "COOKIES", side="left")
        cookies_box = ttk.Combobox(cookies_row, textvariable=self.cookies_var, state="readonly",
                                   values=COOKIES_CHOICES, width=12, style="NetGrab.TCombobox",
                                   font=(MONO, 10))
        cookies_box.pack(side="left", padx=(10, 0))
        self._label(cookies_row, "si YouTube demande une connexion", side="left", padx=(10, 0),
                    dim=True)

        progress = self._panel(outer)
        self.progress = ttk.Progressbar(progress, style="NetGrab.Horizontal.TProgressbar",
                                        mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 8))
        self.title_label = tk.Label(progress, text="Prêt.", bg=PANEL, fg=TEXT, anchor="w",
                                    font=(MONO, 12, "bold"), justify="left", wraplength=720)
        self.title_label.pack(fill="x")
        self.status_label = tk.Label(progress, text="Colle un lien puis clique sur Télécharger.",
                                     bg=PANEL, fg=DIM, anchor="w", font=(MONO, 10),
                                     justify="left", wraplength=720)
        self.status_label.pack(fill="x", pady=(2, 0))
        self.stats_label = tk.Label(progress, text="", bg=PANEL, fg=DIM, anchor="w",
                                    font=(MONO, 9))
        self.stats_label.pack(fill="x")

        actions = tk.Frame(outer, bg=BG)
        actions.pack(fill="x", pady=(2, 6))
        self.download_btn = self._button(actions, "Télécharger", self._start_download,
                                         primary=True, side="left")
        self.download_btn.configure(width=18, height=2)
        self.cancel_btn = self._button(actions, "Annuler", self._cancel_download, side="left",
                                       padx=(10, 0), danger=True)
        self.cancel_btn.configure(width=12, height=2, state="disabled")
        self.open_btn = self._button(actions, "Ouvrir le dossier", self._open_folder, side="right")
        self.open_btn.configure(height=2)

        self._label(outer, "Utilise NetGrab uniquement pour des contenus dont tu as les droits.",
                    dim=True)

    def _header(self, parent: tk.Frame) -> None:
        header = tk.Frame(parent, bg=BG)
        header.pack(fill="x", pady=(0, 10))
        logo_path = app_base_dir() / "assets" / "logo-96.png"
        if logo_path.is_file():
            try:
                self.logo = tk.PhotoImage(file=str(logo_path))
                tk.Label(header, image=self.logo, bg=BG).pack(side="left", padx=(0, 14))
            except tk.TclError:
                pass
        texts = tk.Frame(header, bg=BG)
        texts.pack(side="left", fill="x", expand=True)
        title = tk.Label(texts, text="NETGRAB", bg=BG, fg=GREEN, font=(MONO, 26, "bold"))
        title.pack(anchor="w")
        tk.Label(texts, text="Télécharge tes morceaux depuis un lien — MP3 ou MP4",
                 bg=BG, fg=DIM, font=(MONO, 10)).pack(anchor="w")
        tk.Label(header, text=f"v{VERSION}", bg=BG, fg=DIM,
                 font=(MONO, 9)).pack(side="right", anchor="n")

    def _panel(self, parent: tk.Frame) -> tk.Frame:
        frame = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE,
                         padx=14, pady=10)
        frame.pack(fill="x", pady=(0, 8))
        return frame

    def _label(self, parent, text: str, side=None, dim: bool = False, padx=(0, 0)):
        label = tk.Label(parent, text=text, bg=parent["bg"], fg=DIM,
                         font=(MONO, 9 if not dim else 8))
        if side:
            label.pack(side=side, padx=padx)
        else:
            label.pack(anchor="w")
        return label

    def _button(self, parent, text: str, command, primary: bool = False, danger: bool = False,
                side: str = "left", padx=(0, 0)):
        if primary:
            bg, fg, active_bg = GREEN, "#000000", "#00c732"
        else:
            bg = PANEL_2
            fg = RED if danger else GREEN
            active_bg = "#12241a"
        button = tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                           activebackground=active_bg, activeforeground=fg,
                           disabledforeground="#3f5f47", relief="flat", bd=0,
                           highlightthickness=1, highlightbackground=LINE,
                           font=(MONO, 10, "bold"), cursor="hand2", padx=12, pady=6)
        button.pack(side=side, padx=padx)
        return button

    def _set_icon(self) -> None:
        if os.name == "nt":
            icon = app_base_dir() / "assets" / "netgrab.ico"
            if icon.is_file():
                try:
                    self.root.iconbitmap(default=str(icon))
                except tk.TclError:
                    pass
            return
        png = app_base_dir() / "assets" / "logo-256.png"
        if png.is_file():
            try:
                self.icon_image = tk.PhotoImage(file=str(png))
                self.root.iconphoto(True, self.icon_image)
            except tk.TclError:
                pass

    # -------------------------------------------------------------- actions
    def _paste(self) -> None:
        try:
            data = self.root.clipboard_get()
        except tk.TclError:
            return
        current = self.links.get("1.0", "end-1c").strip()
        self.links.delete("1.0", "end")
        self.links.insert("1.0", (current + "\n" + data).strip() if current else data.strip())

    def _clear_links(self) -> None:
        self.links.delete("1.0", "end")

    def _choose_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.folder_var.get() or str(Path.home()),
                                         title="Dossier de destination")
        if chosen:
            self.folder_var.set(chosen)

    def _open_folder(self) -> None:
        folder = Path(self.folder_var.get().strip() or default_folder())
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(folder))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def _on_mode(self) -> None:
        if self.mode_var.get() == "mp3":
            self.quality_label.configure(text="QUALITÉ AUDIO")
            choices = MP3_CHOICES
            saved = self.cfg.get("mp3_bitrate", "192")
        else:
            self.quality_label.configure(text="QUALITÉ VIDÉO")
            choices = VIDEO_CHOICES
            saved = self.cfg.get("video_quality", "best")
        labels = [label for label, value in choices]
        self.quality_box.configure(values=labels)
        display = next((label for label, value in choices if value == saved), labels[0])
        self.quality_var.set(display)

    def _current_quality(self) -> str:
        choices = MP3_CHOICES if self.mode_var.get() == "mp3" else VIDEO_CHOICES
        for label, value in choices:
            if label == self.quality_var.get():
                return value
        return choices[0][1]

    def _start_download(self) -> None:
        if self.job and self.job.thread.is_alive():
            return
        urls = extract_urls(self.links.get("1.0", "end-1c"))
        if not urls:
            messagebox.showerror(APP_NAME, "Colle au moins un lien (http:// ou https://).")
            return
        if any(not is_valid_url(url) for url in urls):
            messagebox.showerror(APP_NAME, "Un des liens n'est pas valide.")
            return
        folder = Path(self.folder_var.get().strip() or default_folder())
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Impossible d'utiliser ce dossier :\n{exc}")
            return

        mode = self.mode_var.get()
        quality = self._current_quality()
        cookies = self.cookies_var.get()
        self.cfg.update({"folder": str(folder), "mode": mode, "cookies": cookies})
        self.cfg["mp3_bitrate" if mode == "mp3" else "video_quality"] = quality
        save_config(self.cfg)

        self.progress.configure(value=0)
        self.title_label.configure(text="Préparation…", fg=TEXT)
        self.status_label.configure(text="", fg=DIM)
        self.stats_label.configure(text="")
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")

        self.job = DownloadJob(urls, folder, mode, quality, cookies)
        self.job.start()

    def _cancel_download(self) -> None:
        if self.job and self.job.thread.is_alive():
            self.job.cancel.set()
            self.cancel_btn.configure(state="disabled")
            self.status_label.configure(text="Annulation…", fg=RED)

    def _handle_event(self, event: tuple) -> None:
        kind = event[0]
        if kind == "item":
            _, index, total, _url = event
            prefix = f"Élément {index}/{total} — " if total > 1 else ""
            self.status_label.configure(text=f"{prefix}analyse du lien…", fg=DIM)
        elif kind == "title":
            self.title_label.configure(text=event[1], fg=TEXT)
        elif kind == "progress":
            self.progress.configure(value=float(event[1]))
        elif kind == "stats":
            self.stats_label.configure(text=event[1])
        elif kind == "phase":
            self.status_label.configure(text=event[1], fg=DIM)
        elif kind == "file":
            path = Path(event[1])
            self.title_label.configure(text=event[2] or path.stem, fg=GREEN)
            self.status_label.configure(text=f"Enregistré : {path.name}", fg=GREEN)
        elif kind == "error":
            self.status_label.configure(text=event[1], fg=RED)
            self.stats_label.configure(text="")
        elif kind == "finished":
            _, ok, failed, cancelled = event
            if cancelled:
                self.status_label.configure(text="Téléchargement annulé.", fg=RED)
            elif failed:
                self.status_label.configure(
                    text=f"Terminé : {ok} fichier(s) téléchargé(s), {failed} erreur(s).", fg=RED)
            else:
                self.status_label.configure(
                    text=f"Terminé : {ok} fichier(s) téléchargé(s).", fg=GREEN)
            self.download_btn.configure(state="normal")
            self.cancel_btn.configure(state="disabled")
            self.stats_label.configure(text="")
            self.job = None

    def _poll(self) -> None:
        job = self.job
        if job:
            try:
                while True:
                    self._handle_event(job.events.get_nowait())
            except queue.Empty:
                pass
        self.root.after(120, self._poll)

    def on_close(self) -> None:
        if self.job and self.job.thread.is_alive():
            if not messagebox.askyesno(APP_NAME, "Un téléchargement est en cours. Quitter ?"):
                return
            self.job.cancel.set()
        save_config(self.cfg)
        self.root.destroy()


# ------------------------------------------------------------------ lancement
def enable_windows_helpers() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NetGrab.Windows.1")
    except Exception:  # noqa: BLE001
        pass


def run_selftest() -> int:
    lines = [f"{APP_NAME} {VERSION}", f"yt-dlp {yt_dlp.version.__version__}"]
    ok = True
    try:
        import tkinter
        lines.append(f"tk {tkinter.TkVersion}")
    except Exception as exc:  # noqa: BLE001
        ok = False
        lines.append(f"tk erreur : {exc}")
    try:
        from yt_dlp.extractor import gen_extractor_classes
        extractors = sum(1 for _ in gen_extractor_classes())
        lines.append(f"extracteurs yt-dlp : {extractors}")
        ok = ok and extractors > 1000
    except Exception as exc:  # noqa: BLE001
        ok = False
        lines.append(f"extracteurs erreur : {exc}")
    try:
        import yt_dlp_ejs
        lines.append(f"yt-dlp-ejs : {getattr(yt_dlp_ejs, '__version__', 'présent')}")
    except Exception:  # noqa: BLE001
        lines.append("yt-dlp-ejs : absent")
    runtime = find_js_runtime()
    lines.append(f"runtime js : {runtime[0] if runtime else 'aucun'}")
    ffmpeg = find_ffmpeg()
    lines.append(f"ffmpeg : {ffmpeg or 'introuvable'}")
    if ffmpeg:
        try:
            result = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True,
                                    timeout=20)
            lines.append((result.stdout or "sortie vide").splitlines()[0])
            ok = ok and result.returncode == 0
        except Exception as exc:  # noqa: BLE001
            ok = False
            lines.append(f"ffmpeg erreur : {exc}")
    else:
        ok = False
    lines.append(f"résultat : {'OK' if ok else 'ÉCHEC'}")
    text = "\n".join(lines)
    for target in (exe_dir() / "NetGrab-selftest.txt",
                   Path(tempfile.gettempdir()) / "NetGrab-selftest.txt"):
        try:
            target.write_text(text + "\n", encoding="utf-8")
            break
        except OSError:
            continue
    print(text)
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog=APP_NAME, add_help=False)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--version", action="store_true")
    args, _ = parser.parse_known_args()
    if args.version:
        print(f"{APP_NAME} {VERSION} — yt-dlp {yt_dlp.version.__version__}")
        return
    if args.selftest:
        raise SystemExit(run_selftest())

    add_bundled_runtimes_to_path()
    enable_windows_helpers()
    root = tk.Tk()
    app = NetGrabApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    app._poll()
    root.mainloop()


if __name__ == "__main__":
    main()
