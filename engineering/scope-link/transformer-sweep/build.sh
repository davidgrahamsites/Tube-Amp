#!/bin/bash
set -euo pipefail
scope_root="$(cd "$(dirname "$0")/.." && pwd)"
stage="${1:?provide an empty temporary directory}"
case "${2:-}" in
    "") tool=TransformerSeries ;;
    --levels) tool=InputLevels ;;
    --five) tool=FiveTones ;;
    --output-levels) tool=OutputLevels ;;
    *) echo "Invalid capture mode" >&2; exit 2 ;;
esac
libusb_prefix="${SCOPE_LIBUSB_PREFIX:-/opt/homebrew/opt/libusb}"
library="$libusb_prefix/lib/libusb-1.0.0.dylib"
minimum="$(xcrun vtool -show-build "$library" | awk '$1 == "minos" { print ($2 + 0 < 14 ? "14.0" : $2); exit }')"
target="arm64-apple-macos$minimum"
objects=()
for source in "$scope_root"/transport/*.c; do
    object="$stage/$(basename "$source" .c).o"
    xcrun clang -target "$target" -std=c11 -Wall -Wextra -Werror \
        -I"$libusb_prefix/include/libusb-1.0" -I"$libusb_prefix/include" -c "$source" -o "$object"
    objects+=("$object")
done
xcrun swiftc -target "$target" -swift-version 6 -warnings-as-errors -parse-as-library \
    -module-cache-path "$stage/Modules" \
    -import-objc-header "$scope_root/build/ScopeLinkBridge.h" \
    "$scope_root"/transport/*.swift "$scope_root"/session/*.swift "$scope_root"/bench/*.swift "$scope_root"/sweep/*.swift "$scope_root"/transformer-sweep/"$tool".swift \
    "${objects[@]}" "$library" -Xlinker -rpath -Xlinker "$libusb_prefix/lib" -o "$stage/$tool"
