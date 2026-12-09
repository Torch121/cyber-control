#!/usr/bin/env bash
# Build dist/cyber-control_<version>_all.deb  (needs: dpkg-deb)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
VERSION=$(python3 -c "import re;print(re.search(r'__version__ = \"(.+?)\"',open('cyber_control/__init__.py').read())[1])")
PKG=cyber-control
STAGE=$ROOT/build/deb/${PKG}_${VERSION}_all
rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/usr/lib/cyber-control" "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" "$STAGE/usr/share/doc/$PKG" "$STAGE/lib/udev/rules.d"

cp -r cyber_control "$STAGE/usr/lib/cyber-control/"
find "$STAGE" -name __pycache__ -prune -exec rm -rf {} +
rm -f "$STAGE"/usr/lib/cyber-control/cyber_control/data/cyber-control-*.png

cat > "$STAGE/usr/bin/cyber-control" <<'EOF'
#!/bin/sh
PYTHONPATH=/usr/lib/cyber-control${PYTHONPATH:+:$PYTHONPATH} exec python3 -m cyber_control "$@"
EOF
chmod 755 "$STAGE/usr/bin/cyber-control"

install -m 644 packaging/cyber-control.desktop "$STAGE/usr/share/applications/cyber-control.desktop"
install -m 644 packaging/70-cyber-control.rules "$STAGE/lib/udev/rules.d/70-cyber-control.rules"
for size in 48 64 128 256; do
  install -D -m 644 "cyber_control/data/cyber-control-$size.png" \
    "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps/cyber-control.png"
done
install -D -m 644 cyber_control/data/cyber-control.svg "$STAGE/usr/share/icons/hicolor/scalable/apps/cyber-control.svg"
install -m 644 LICENSE "$STAGE/usr/share/doc/$PKG/copyright"
install -m 644 NOTICE.md README.md "$STAGE/usr/share/doc/$PKG/"

INSTALLED=$(du -sk "$STAGE" | cut -f1)
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-pyqt6 | python3-pyqt5, udev, pkexec | policykit-1
Installed-Size: $INSTALLED
Maintainer: Cyber Control contributors <noreply@example.invalid>
Homepage: https://github.com/BruceZhang1993/open-inphic-driver
Description: Unofficial settings app for the INPHIC Cyber mouse
 Change DPI steps, polling rate, lighting, sleep timers and lift-off height.
 English and Arabic interface. Not affiliated with INPHIC. Based on the MIT
 licensed open-inphic-driver. No firmware flashing.
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = configure ] && command -v udevadm >/dev/null 2>&1; then
  udevadm control --reload-rules || true
  udevadm trigger --subsystem-match=hidraw --action=add || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t /usr/share/icons/hicolor 2>/dev/null || true
fi
exit 0
EOF
cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v udevadm >/dev/null 2>&1; then
  udevadm control --reload-rules || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/postrm"
find "$STAGE" -type d -exec chmod 755 {} +

mkdir -p dist
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "dist/${PKG}_${VERSION}_all.deb"
echo "Built dist/${PKG}_${VERSION}_all.deb"
