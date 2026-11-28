#!/usr/bin/env bash
# Packs dist/SubBridge.app into dist/SubBridge-<version>-macOS-<arch>.dmg
set -euo pipefail
VERSION="${1:?version}"; ARCH="${2:-$(uname -m)}"
STAGE="$(mktemp -d)"
cp -R dist/SubBridge.app "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "SubBridge" -srcfolder "$STAGE" -ov -format UDZO "dist/SubBridge-${VERSION}-macOS-${ARCH}.dmg"
rm -rf "$STAGE"
