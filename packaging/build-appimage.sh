#!/usr/bin/env bash
# Build dist/Cyber_Control-<version>-x86_64.AppImage with a bundled Python and PyQt6.
# Needs: python3, pip, curl, network access. Does not need FUSE.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
VERSION=$(python3 -c "import re;print(re.search(r'__version__ = \"(.+?)\"',open('cyber_control/__init__.py').read())[1])")
WORK=$ROOT/build/appimage
rm -rf "$WORK"; mkdir -p "$WORK/app" "$ROOT/dist"

python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q --upgrade pip wheel python-appimage
"$WORK/venv/bin/pip" wheel -q --no-deps . -w "$WORK/wheel"

cp packaging/cyber-control.desktop "$WORK/app/cyber-control.desktop"
cp cyber_control/data/cyber-control.png "$WORK/app/cyber-control.png"
cat > "$WORK/app/entrypoint.sh" <<'EOF'
#!/bin/bash
{{ python-executable }} -m cyber_control "$@"
EOF
printf 'PyQt6\n%s\n' "$(ls "$WORK"/wheel/cyber_control-*.whl)" > "$WORK/app/requirements.txt"

( cd "$WORK" && "$WORK/venv/bin/python-appimage" build app -p 3.11 -l manylinux2014_x86_64 \
    -n cyber-control --no-packaging "$WORK/app" )
APPDIR=$(find "$WORK" -maxdepth 2 -name AppRun -printf '%h\n' | head -1)
[ -n "$APPDIR" ] || { echo "AppDir not found"; exit 1; }
echo "AppDir: $APPDIR"

# Slim down: the app only needs QtCore, QtGui, QtWidgets, QtSvg (and QtDBus for desktop integration).
SP=$(find "$APPDIR" -type d -name site-packages | head -1)
QT="$SP/PyQt6/Qt6"
if [ -d "$QT" ]; then
  rm -rf "$QT/qml" "$QT/translations" "$QT/lib/cmake"
  for m in Quick QuickWidgets QuickControls2 QuickTemplates2 QuickLayouts QuickDialogs2 QuickShapes Qml QmlModels QmlWorkerScript QmlMeta QmlCore \
           Pdf PdfWidgets Designer DesignerComponents Help Test Sql 3DCore OpenGLWidgets Multimedia MultimediaWidgets \
           WebChannel WebSockets Nfc Bluetooth Sensors SerialPort Positioning Location RemoteObjects Scxml StateMachine \
           TextToSpeech VirtualKeyboard SpatialAudio ShaderTools Quick3D; do
    rm -f "$QT"/lib/libQt6${m}*.so* 2>/dev/null || true
  done
  for m in Quick QtQuick QtQml QtPdf QtDesigner QtHelp QtTest QtSql QtMultimedia QtMultimediaWidgets QtOpenGL QtOpenGLWidgets QtNetwork \
           QtPrintSupport QtSensors QtSerialPort QtBluetooth QtNfc QtPositioning QtRemoteObjects QtWebSockets QtWebChannel \
           QtStateMachine QtTextToSpeech QtXml QtQuick3D QtQuickWidgets QtSpatialAudio QtDBus_unused; do
    rm -f "$SP"/PyQt6/${m}.abi3.so "$SP"/PyQt6/${m}.pyi 2>/dev/null || true
  done
  rm -f "$QT"/lib/libav*.so* "$QT"/lib/libsw*.so* "$QT"/lib/libQt6Labs*.so* "$QT"/lib/libQt6Quick*.so* "$QT"/lib/libQt6Concurrent*.so*
  rm -rf "$QT"/plugins/{qmllint,qmlls,assetimporters,geometryloaders,renderers,renderplugins,sceneparsers,scxmldatamodel,help}
  rm -rf "$QT/plugins/qmltooling" "$QT/plugins/designer" "$QT/plugins/sqldrivers" "$QT/plugins/position" \
         "$QT/plugins/sensors" "$QT/plugins/multimedia" "$QT/plugins/networkinformation" "$QT/plugins/tls" \
         "$QT/plugins/generic" "$QT/plugins/texttospeech"
fi
find "$APPDIR" -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find "$APPDIR" -name 'test' -path '*python3*' -prune -exec rm -rf {} + 2>/dev/null || true
cp LICENSE NOTICE.md "$APPDIR/" 2>/dev/null || true

TOOL=$WORK/appimagetool
curl -sL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x "$TOOL"
OUT=$ROOT/dist/Cyber_Control-$VERSION-x86_64.AppImage
ARCH=x86_64 "$TOOL" --appimage-extract-and-run -n --comp zstd --mksquashfs-opt -Xcompression-level --mksquashfs-opt 19 "$APPDIR" "$OUT"
chmod +x "$OUT"
echo "Built $OUT"
