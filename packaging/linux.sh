#!/usr/bin/env bash
set -euo pipefail
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/DEBIAN" "$stage/opt" "$stage/usr/bin" "$stage/usr/share/applications" artifacts
cp -a 'dist/Imaginy 3D Preview' "$stage/opt/imaginy-3d-preview"
ln -s '/opt/imaginy-3d-preview/Imaginy 3D Preview' "$stage/usr/bin/imaginy-3d-preview"
cat > "$stage/usr/share/applications/imaginy-3d-preview.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Imaginy 3D Preview
Exec=imaginy-3d-preview %f
Categories=Utility;
Terminal=false
EOF
cat > "$stage/DEBIAN/control" <<'EOF'
Package: imaginy-3d-preview
Version: 1.0.0
Architecture: amd64
Maintainer: Nycholas Ferreira <nyco3d@gmail.com>
Depends: libc6 (>= 2.39), libgl1, libegl1, libglib2.0-0t64, libdbus-1-3, libfontconfig1, libx11-xcb1, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0, libxcb-xkb1, libxkbcommon-x11-0, libnss3, libasound2t64, libgbm1, libxcomposite1, libxdamage1, libxrandr2, libxtst6, libdrm2, libxfixes3, libxrender1, libxi6, libatk-bridge2.0-0t64, libcups2t64
Description: Imaginy 3D Preview desktop application
EOF
chmod 0755 "$stage/DEBIAN"
dpkg-deb -Zxz --root-owner-group --build "$stage" "artifacts/imaginy-3d-preview-ubuntu24-amd64.deb"
