#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
project="$PWD"
python="$(command -v python3)"
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT
app="$build/Open Radio.app"
contents="$app/Contents"
mkdir -p "$contents/MacOS" "$contents/Resources" "$build/Radio.iconset"
swiftc -module-cache-path "/private/tmp/openradio-swift-cache" mac/OpenRadio.swift -o "$contents/MacOS/OpenRadio"
swiftc -module-cache-path "/private/tmp/openradio-swift-cache" mac/Icon.swift -o "$build/draw-icon"
"$build/draw-icon" "$build/Radio.iconset"
"$python" - "$build/Radio.iconset" "$contents/Resources/Radio.icns" <<'PY'
from pathlib import Path
import sys
icons = Path(sys.argv[1])
chunks = []
for size, code in [(16, b"icp4"), (32, b"icp5"), (128, b"ic07"), (256, b"ic08"), (512, b"ic09"), (1024, b"ic10")]:
    name = f"icon_{size}x{size}.png" if size < 1024 else "icon_512x512@2x.png"
    data = (icons / name).read_bytes()
    chunks.append(code + (len(data) + 8).to_bytes(4, "big") + data)
payload = b"".join(chunks)
Path(sys.argv[2]).write_bytes(b"icns" + (len(payload) + 8).to_bytes(4, "big") + payload)
PY
"$python" - "$contents/Info.plist" "$project" "$python" <<'PY'
import plistlib, sys
with open(sys.argv[1], 'wb') as file:
    plistlib.dump({
        'CFBundleName': 'Open Radio', 'CFBundleDisplayName': 'Open Radio',
        'CFBundleIdentifier': 'local.openradio.desktop', 'CFBundleExecutable': 'OpenRadio',
        'CFBundleIconFile': 'Radio.icns', 'CFBundlePackageType': 'APPL',
        'CFBundleVersion': '1', 'CFBundleShortVersionString': '0.2.1',
        'NSHighResolutionCapable': True, 'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
        'RadioProject': sys.argv[2], 'RadioPython': sys.argv[3],
    }, file)
PY
codesign --force --sign - "$app"
codesign --verify --strict "$app"
mkdir -p mac/build
ditto "$app" "mac/build/Open Radio.app"
