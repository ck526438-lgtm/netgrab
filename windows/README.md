# NetGrab pour Windows

Version bureau de NetGrab : une application Windows autonome (`NetGrab.exe`) pour
télécharger des morceaux en **MP3** ou des vidéos en **MP4** depuis un lien
(YouTube, TikTok, Instagram, Facebook, X, Vimeo…).

Distribution autonome en un dossier (`NetGrab.exe` + bibliothèques, livré en ZIP) :
interface Tkinter, moteur [yt-dlp](https://github.com/yt-dlp/yt-dlp) et **FFmpeg embarqué**
(aucune installation à faire pour l'utilisateur final).

Le code de l'interface et du moteur est partagé avec la version Linux
([`desktop/netgrab_app.py`](../desktop/netgrab_app.py)).

## Fonctions

- Colle un ou **plusieurs liens** (un par ligne) : ils sont téléchargés à la suite.
- **MP3** : 320 / 192 / 128 kbit/s, avec métadonnées et pochette intégrées.
- **MP4** : meilleure qualité, 1080p, 720p ou 480p (H.264 + AAC).
- Choix du dossier de destination (mémorisé), dossier `Musique\NetGrab` par défaut.
- Barre de progression, vitesse, temps restant, bouton **Annuler**.
- Option **Cookies** (Chrome / Edge / Firefox) si YouTube demande une connexion.
- Aucun serveur, aucune donnée envoyée ailleurs : le PC télécharge directement.

## Obtenir l'EXE sans PC de développement

Pousse ce dossier sur GitHub (branche `main`) : l'action
**Build Windows EXE** compile `NetGrab.exe` avec FFmpeg, crée `NetGrab-Windows.zip`
et le publie dans **Releases** (tag `win-build-N`). Compte ~10 min par build.

## Compiler soi-même (Windows)

Prérequis : Windows 10/11, [Python 3.12](https://www.python.org/downloads/) (coche
« Add python.exe to PATH »). Connexion Internet au premier build (FFmpeg est
téléchargé automatiquement).

```bat
cd windows
build.bat
```

Le résultat est `windows\dist\NetGrab\NetGrab.exe` (~250 Mo avec FFmpeg) et
l'archive prête à distribuer `windows\dist\NetGrab-Windows.zip` (~100 Mo). Garde
tout le dossier ensemble : l'exe seul ne fonctionne pas.

Build manuel équivalent :

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.venv\Scripts\python.exe make_assets.py
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean netgrab.spec
```

## Utilisation

1. Décompresse `NetGrab-Windows.zip` où tu veux (Bureau, `C:\Tools`…).
2. Lance `NetGrab.exe` (aucune installation ; déplace toujours le dossier entier).
3. Colle un lien YouTube puis clique **Télécharger**.
4. Le fichier apparaît dans le dossier choisi (par défaut `Musique\NetGrab`).

Vérification rapide de l'installation :

```bat
NetGrab.exe --selftest
```

écrit `NetGrab-selftest.txt` à côté de l'EXE (versions yt-dlp / FFmpeg).

Pour un exe mono-fichier (démarrage plus lent, ~30 s d'extraction à chaque lancement) :

```bat
set NETGRAB_ONEFILE=1
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean netgrab.spec
```

## Notes

- YouTube fait évoluer son site : si un téléchargement échoue, recompile l'EXE avec
  la dernière version de yt-dlp (ou récupère le dernier build publié par la CI).
- L'option **Cookies** aide quand YouTube demande « Confirmez que vous n'êtes pas un bot ».
- Les vidéos privées ou nécessitant un abonnement ne sont pas prises en charge.
- Utilise NetGrab uniquement pour des contenus dont tu as les droits ou l'autorisation.

## Licence des composants

- yt-dlp : Unlicense. FFmpeg (build Gyan « essentials ») : GPL v3 — voir
  https://www.gyan.dev/ffmpeg/builds/.
