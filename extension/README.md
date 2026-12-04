# NetGrab — extension navigateur

Petite extension Chrome / Edge (Manifest V3) : depuis la barre d'outils, elle envoie la vidéo
de l'onglet courant (ou un lien collé) au serveur NetGrab, puis le navigateur enregistre le
fichier dans tes téléchargements — la popup peut être fermée, le service worker continue seul.

## Installation (Chrome, Edge, Brave, Opera)

1. Télécharge le projet (ou clone-le) : le dossier `extension/` doit être sur ton disque.
2. Ouvre `chrome://extensions` (ou `edge://extensions`).
3. Active **Mode développeur** (en haut à droite).
4. Clique **Charger l'extension non empaquetée** et choisis le dossier `extension/`.
5. Épingle l'icône NetGrab dans la barre d'outils.

## Configuration

1. L'extension utilise par défaut le serveur public
   [netgrab-web.onrender.com](https://netgrab-web.onrender.com). Pour un serveur à toi,
   lance `web/` ou déploie-le (Render, VPS…).
2. Clique sur l'icône NetGrab → **⚙**.
3. L'adresse du serveur est pré-remplie (`https://netgrab-web.onrender.com`) ; remplace-la par
   `http://localhost:8000` si tu utilises ton propre serveur, puis saisis le mot de passe si
   le serveur en demande un.
4. **Enregistrer** : Chrome demande l'autorisation d'accéder à cette adresse — accepte.

L'extension ne demande l'accès qu'à l'adresse du serveur que tu as saisie (permission
optionnelle), jamais à tous les sites.

## Utilisation

- Sur une page vidéo (YouTube, TikTok, Instagram…), clique sur l'icône : le lien de l'onglet
  est déjà rempli, l'aperçu s'affiche.
- Choisis la qualité (Meilleure, 1080p, 720p, 480p) puis **Télécharger la vidéo**, ou **♪ MP3**.
- La progression s'affiche dans la popup et sur le badge de l'icône ; le fichier arrive
  directement dans les téléchargements du navigateur.
- Pour un autre lien, colle-le simplement dans le champ.

## À savoir

- Le serveur NetGrab (`web/`) doit être accessible : l'extension n'embarque pas yt-dlp.
- Le mot de passe se saisit dans ⚙. Si le navigateur ne conserve pas la session, ouvre le site
  NetGrab dans un onglet, connecte-toi, puis rouvre l'extension (le cookie est alors partagé).
- Si un site bloque le serveur (YouTube bloque souvent les hébergeurs gratuits), essaie
  depuis un serveur local.
- Firefox n'est pas pris en charge pour l'instant (service worker MV3).
- N'utilise NetGrab que pour des contenus dont tu as les droits ou l'autorisation.
