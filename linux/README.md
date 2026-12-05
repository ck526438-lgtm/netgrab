# NetGrab pour Kali Linux (Debian amd64)

Version Linux de NetGrab : colle un ou plusieurs liens, récupère les morceaux en
**MP3** (320/192/128 kbit/s, métadonnées et pochette) ou les vidéos en **MP4**
(meilleure qualité, 1080p, 720p, 480p).

Application de bureau Tkinter avec [yt-dlp](https://github.com/yt-dlp/yt-dlp) et
**FFmpeg statique embarqué** : rien d'autre à installer pour télécharger.

## Installer sur Kali

1. Télécharge `netgrab_<version>_amd64.deb` depuis les **Releases** GitHub
   (tag `linux-build-N`).
2. Installe-le :

```bash
sudo apt install ./netgrab_1.0.0_amd64.deb
```

3. Lance **NetGrab** depuis le menu applications, ou en terminal :

```bash
netgrab
```

Désinstallation : `sudo apt remove netgrab`.

## Version portable (sans installation)

```bash
tar -xzf NetGrab-Linux-x86_64.tar.gz
./NetGrab/NetGrab
```

Garde le dossier `NetGrab` complet (`NetGrab` + `_internal`).

## Compiler soi-même

Prérequis (Kali/Debian) :

```bash
sudo apt install python3 python3-venv python3-tk dpkg
```

Puis :

```bash
cd linux
./build.sh
```

Résultats :

- `linux/dist/netgrab_<version>_amd64.deb`
- `linux/dist/NetGrab-Linux-x86_64.tar.gz`

L'action GitHub **Build Linux (Kali)** fait la même chose et publie les deux
fichiers dans les Releases à chaque mise à jour de `linux/` ou `desktop/`.

## Notes

- Binaire **x86_64** uniquement (Kali standard, Debian/Ubuntu 64 bits).
- Option **Cookies** (Chrome/Edge/Firefox) si YouTube demande une connexion.
- YouTube évolue souvent : recompile ou récupère le dernier build de la CI pour
  avoir la dernière version de yt-dlp.
- Utilise NetGrab uniquement pour des contenus dont tu as les droits ou l'autorisation.

## Composants

- yt-dlp : Unlicense — FFmpeg statique (johnvansickle.com / BtbN) : GPL.
