# NetGrab

**Site : https://ck526438-lgtm.github.io/netgrab/**
**Version web : https://netgrab-web.onrender.com**

Application Android pour télécharger des vidéos en haute qualité à partir d'un lien
(YouTube, TikTok, Instagram, Facebook, X, Snapchat, Pinterest, Vimeo et 1000+ sites).
Moteur : [yt-dlp](https://github.com/yt-dlp/yt-dlp) + FFmpeg via
[youtubedl-android](https://github.com/yausername/youtubedl-android).

## Fonctions

- Coller un lien, ou **Partager > NetGrab** depuis n'importe quelle appli
- Qualité : meilleure dispo (4K/2K), 1080p, 720p, 480p
- Bouton dédié « Télécharger en MP3 » (audio seul, enregistré dans `Musique/NetGrab`)
- Fusion vidéo + audio en MP4, enregistrement dans `Films/NetGrab` (visible dans la galerie)
  et `Musique/NetGrab` pour l'audio
- Mise à jour automatique du moteur yt-dlp (1 fois par jour) + bouton manuel
- Annulation en cours de téléchargement

## Obtenir l'APK (sans PC)

1. Crée un dépôt GitHub et envoie-y ce dossier (branche `main`).
2. L'onglet **Actions** compile l'APK automatiquement (~5 min).
3. Télécharge `NetGrab.apk` depuis **Releases** et installe-le.

## Compiler en local

Android Studio (JDK 17) : ouvrir le dossier puis *Run*, ou `gradle assembleDebug` (Gradle 8.7).

## Limites connues (v1.0)

- Le téléchargement s'arrête si l'appli est fermée (pas encore de service en arrière-plan).
- Vidéos privées / avec connexion obligatoire non prises en charge.
- N'utilise l'appli que pour des contenus dont tu as les droits ou l'autorisation.

## Version web

Le dossier [`web/`](web/) contient NetGrab Web : la même chose dans le navigateur (PC, iPhone, Android),
avec son serveur à lancer en local ou à héberger. La vidéo se prévisualise dans la page puis se
télécharge directement dans le navigateur (barre de progression, repli sur le téléchargement classique
sur mobile). Voir [`web/README.md`](web/README.md).

## Version Windows (EXE)

Le dossier [`windows/`](windows/) contient **NetGrab pour Windows** : la même chose en
application de bureau autonome, sans navigateur ni serveur. Un dossier portable avec
`NetGrab.exe` et FFmpeg embarqué pour télécharger des morceaux en MP3 ou des vidéos en MP4. L'action GitHub
**Build Windows EXE** compile et publie l'archive `NetGrab-Windows.zip` dans **Releases** ;
pour compiler localement, lance `windows\build.bat`. Voir [`windows/README.md`](windows/README.md).

## Version Linux / Kali

Le dossier [`linux/`](linux/) fournit la version Linux (Kali / Debian x86_64) : paquet
`.deb` à installer avec `apt` et archive portable, avec FFmpeg statique embarqué.
L'action GitHub **Build Linux (Kali)** publie les deux fichiers dans **Releases** ;
pour compiler localement, lance `linux/build.sh`. Voir [`linux/README.md`](linux/README.md).

## Extension navigateur

Le dossier [`extension/`](extension/) contient une extension Chrome / Edge (Manifest V3) : depuis la
barre d'outils, elle envoie la vidéo de l'onglet courant (ou un lien collé) au serveur NetGrab puis
le navigateur enregistre le fichier. Installation et réglages : [`extension/README.md`](extension/README.md).
