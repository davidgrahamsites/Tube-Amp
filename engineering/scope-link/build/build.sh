#!/bin/bash
set -euo pipefail

scope_root="$(cd "$(dirname "$0")/.." && pwd)"
destination="${1:?Supply an absolute .app output path}"
case "$destination" in
    /*.app) ;;
    *) echo "Supply an absolute .app output path." >&2; exit 2 ;;
esac

libusb_prefix="${SCOPE_LIBUSB_PREFIX:-/opt/homebrew/opt/libusb}"
library="$libusb_prefix/lib/libusb-1.0.0.dylib"
license="$libusb_prefix/COPYING"
if [[ ! -f "$library" || ! -f "$license" ]]; then
    echo "Install Apple Silicon libusb or set SCOPE_LIBUSB_PREFIX." >&2
    exit 2
fi
library_minimum="$(xcrun vtool -show-build "$library" | awk '$1 == "minos" { print $2; exit }')"
if [[ -z "$library_minimum" ]]; then
    echo "Could not determine the macOS version required by libusb." >&2
    exit 2
fi
macos_minimum="$(awk -v version="$library_minimum" 'BEGIN { print (version + 0 < 14 ? "14.0" : version) }')"

if [[ -e "$destination" || -L "$destination" ]]; then
    existing_id="$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$destination/Contents/Info.plist" 2>/dev/null || true)"
    if [[ -L "$destination" || "$existing_id" != "local.renegade.scopelink" ]]; then
        echo "The output path contains a different app." >&2
        exit 2
    fi
fi

parent="$(dirname "$destination")"
mkdir -p "$parent"
stage="$(mktemp -d "$parent/.scope-link-build.XXXXXX")"
cleanup() {
    if [[ -e "$stage/previous.app" && ! -e "$destination" ]]; then
        mv "$stage/previous.app" "$destination" || return
    fi
    rm -rf "$stage"
}
trap cleanup EXIT
bundle="$stage/Scope Link.app/Contents"
mkdir -p "$bundle"/{MacOS,Frameworks,Resources}
cp "$scope_root/build/Info.plist" "$bundle/Info.plist"
/usr/libexec/PlistBuddy -c "Set LSMinimumSystemVersion $macos_minimum" "$bundle/Info.plist"
cp "$scope_root/assets/ScopeLink.icns" "$bundle/Resources/ScopeLink.icns"
drawing="$scope_root/../component-selection/current-build/mable-probe/hookup.svg"
rsvg-convert "$drawing" -o "$bundle/Resources/MableWiring.png"
cp "$license" "$bundle/Resources/libusb-COPYING.txt"
cp -L "$library" "$bundle/Frameworks/libusb-1.0.0.dylib"
install_name_tool -id '@rpath/libusb-1.0.0.dylib' "$bundle/Frameworks/libusb-1.0.0.dylib"

usb_objects=()
for usb_source in "$scope_root"/transport/*.c; do
    object="$stage/$(basename "$usb_source" .c).o"
    xcrun clang -target "arm64-apple-macos$macos_minimum" -std=c11 -Wall -Wextra -Werror \
        -I"$libusb_prefix/include/libusb-1.0" -I"$libusb_prefix/include" \
        -c "$usb_source" -o "$object"
    usb_objects+=("$object")
done

audio_objects=()
for audio_source in "$scope_root"/audio/*.c; do
    object="$stage/$(basename "$audio_source" .c).o"
    xcrun clang -target "arm64-apple-macos$macos_minimum" -std=c11 -O2 -Wall -Wextra -Werror \
        -c "$audio_source" -o "$object"
    audio_objects+=("$object")
done

xcrun swiftc -target "arm64-apple-macos$macos_minimum" -swift-version 6 -warnings-as-errors -O -parse-as-library \
    -module-cache-path "$stage/Modules" \
    -import-objc-header "$scope_root/build/ScopeLinkBridge.h" \
    "$scope_root"/transport/*.swift "$scope_root"/session/*.swift "$scope_root"/bench/*.swift "$scope_root"/sweep/*.swift "$scope_root"/app/*.swift "${usb_objects[@]}" "${audio_objects[@]}" \
    "$bundle/Frameworks/libusb-1.0.0.dylib" \
    -framework AudioToolbox -framework CoreAudio -framework CoreFoundation \
    -Xlinker -rpath -Xlinker '@executable_path/../Frameworks' \
    -o "$bundle/MacOS/ScopeLink"

codesign --force --sign - "$bundle/Frameworks/libusb-1.0.0.dylib"
codesign --force --sign - "$stage/Scope Link.app"
codesign --verify --deep --strict "$stage/Scope Link.app"

if [[ -e "$destination" ]]; then
    mv "$destination" "$stage/previous.app"
fi
mv "$stage/Scope Link.app" "$destination"
printf '%s\n' "$destination"
