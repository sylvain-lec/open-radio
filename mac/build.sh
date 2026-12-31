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
target=()
if [[ ${1:-} == --portable ]]; then
    arch="${2:?Specify arm64 or x86_64}"
    case "$arch" in
        arm64) runtime=aarch64; digest=d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8 ;;
        x86_64) runtime=x86_64; digest=f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0 ;;
        *) exit 1 ;;
    esac
    target=(-target "$arch-apple-macos13.0")
    archive="${3:-$build/python.tar.gz}"
    if [[ ! -f "$archive" ]]; then
        curl -fsSL "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.13.18%2B20261215-$runtime-apple-darwin-install_only_stripped.tar.gz" -o "$archive"
    fi
    echo "$digest  $archive" | shasum -a 256 -c -
    resources="$contents/Resources"
    tar -xzf "$archive" -C "$resources"
    mkdir "$resources/radio"
    cp ./*.py "$resources/radio/"
    cp -R web "$resources/radio/"
    find "$resources/radio" -name .DS_Store -delete
    find "$resources/python" -type f \( -name "*.so" -o -name "*.dylib" -o -name python3.13 \) -print0 | while IFS= read -r -d '' binary; do
        if [[ $(file -b "$binary") == Mach-O* ]]; then
            codesign --force --sign - "$binary"
        fi
    done
    project=""
    pythonPath=""
else
    pythonPath="$python"
fi
swiftc ${target[@]+"${target[@]}"} -module-cache-path "/private/tmp/openradio-swift-cache" mac/OpenRadio.swift -o "$contents/MacOS/OpenRadio"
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
"$python" - "$contents/Info.plist" "$project" "$pythonPath" <<'PY'
import plistlib, sys
with open(sys.argv[1], 'wb') as file:
    info = {
        'CFBundleName': 'Open Radio', 'CFBundleDisplayName': 'Open Radio',
        'CFBundleIdentifier': 'local.openradio.desktop', 'CFBundleExecutable': 'OpenRadio',
        'CFBundleIconFile': 'Radio.icns', 'CFBundlePackageType': 'APPL',
        'CFBundleVersion': '4', 'CFBundleShortVersionString': '0.2.4',
        'NSHighResolutionCapable': True, 'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True},
    }
    if sys.argv[2]:
        info.update(RadioProject=sys.argv[2], RadioPython=sys.argv[3])
    plistlib.dump(info, file)
PY
codesign --force --sign - "$app"
codesign --verify --strict "$app"
mkdir -p mac/build
if [[ ${1:-} == --portable ]]; then
    codesign --verify --deep --strict "$app"
    ditto -c -k --keepParent "$app" "mac/build/Open-Radio-$arch.zip"
else
    ditto "$app" "mac/build/Open Radio.app"
fi
