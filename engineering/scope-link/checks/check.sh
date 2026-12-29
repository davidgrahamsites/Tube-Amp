#!/bin/bash
set -euo pipefail
scope_root="$(cd "$(dirname "$0")/.." && pwd)"
stage="$(mktemp -d "${TMPDIR:-/tmp}/scopelink-check.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
xcrun swiftc -D DIP_ROUTE_CHECK -swift-version 6 -warnings-as-errors -parse-as-library \
    "$scope_root/sweep/DipRoute.swift" "$scope_root/checks/DipRouteChecks.swift" -o "$stage/DipRoutes"
"$stage/DipRoutes"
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
    "$scope_root"/transport/*.swift "$scope_root"/session/*.swift "$scope_root"/bench/*.swift "$scope_root"/sweep/*.swift "$scope_root"/app/BenchCommand.swift "$scope_root"/app/RunCommand.swift "$scope_root"/checks/*.swift \
    "${objects[@]}" "$library" -Xlinker -rpath -Xlinker "$libusb_prefix/lib" -o "$stage/LiveFeedChecks"
"$stage/LiveFeedChecks" "$scope_root/evidence/2026-12-12-ch1.png"
