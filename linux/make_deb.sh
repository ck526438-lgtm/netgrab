#!/usr/bin/env bash
# Construit dist/netgrab_<version>_amd64.deb à partir de dist/NetGrab.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x dist/NetGrab/NetGrab ]; then
    echo "Erreur : compile d'abord l'application (build.sh)." >&2
    exit 1
fi
if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "Erreur : dpkg-deb est requis (paquet dpkg)." >&2
    exit 1
fi

VERSION=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' ../desktop/netgrab_app.py | head -1)
ARCH=amd64
PKG="netgrab_${VERSION}_${ARCH}"
PKG_ROOT="build-deb/${PKG}"

rm -rf build-deb
mkdir -p "$PKG_ROOT/DEBIAN" \
         "$PKG_ROOT/opt/netgrab" \
         "$PKG_ROOT/usr/bin" \
         "$PKG_ROOT/usr/share/applications" \
         "$PKG_ROOT/usr/share/icons/hicolor/256x256/apps"

cp -a dist/NetGrab/. "$PKG_ROOT/opt/netgrab/"
cp netgrab.desktop "$PKG_ROOT/usr/share/applications/netgrab.desktop"
cp assets/netgrab.png "$PKG_ROOT/usr/share/icons/hicolor/256x256/apps/netgrab.png"

cat > "$PKG_ROOT/usr/bin/netgrab" <<'EOF'
#!/bin/sh
exec /opt/netgrab/NetGrab "$@"
EOF
chmod 755 "$PKG_ROOT/usr/bin/netgrab"

cat > "$PKG_ROOT/DEBIAN/control" <<EOF
Package: netgrab
Version: ${VERSION}
Architecture: ${ARCH}
Maintainer: ck526438-lgtm <242199136+ck526438-lgtm@users.noreply.github.com>
Section: video
Priority: optional
Depends: libc6, libx11-6, libxft2, libfontconfig1, libtk8.6, libtcl8.6, libxss1
Description: Telechargeur MP3/MP4 par lien (yt-dlp + FFmpeg)
 NetGrab telecharge des morceaux en MP3 ou des videos en MP4 depuis un lien
 (YouTube, TikTok, Instagram, Facebook, X, Vimeo et 1000+ sites).
 Moteur yt-dlp avec FFmpeg embarque ; interface de bureau.
Homepage: https://github.com/ck526438-lgtm/netgrab
EOF

cat > "$PKG_ROOT/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
EOF
chmod 755 "$PKG_ROOT/DEBIAN/postinst"

mkdir -p dist
dpkg-deb --root-owner-group --build "$PKG_ROOT" "dist/${PKG}.deb"
echo "Paquet créé : dist/${PKG}.deb"
