#!/bin/bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here/../../../.."
T="$(mktemp -d "${TMPDIR:-/tmp}/renegade-worksheet.XXXXXX")"
trap 'rm -rf "$T"' EXIT
cp "$here/Preview.swift" "$T/Preview.swift"
set -e
(cd engineering/scope-link
bash checks/check.sh >"$T/offline" 2>&1 || { tail -20 "$T/offline"; exit 1; }
tail -12 "$T/offline"
bash build/build.sh "$T/Scope Link.app" >"$T/buildlog" 2>&1 || { tail -25 "$T/buildlog"; exit 1; }
codesign -v --strict --deep "$T/Scope Link.app"
cmp "$T/Scope Link.app/Contents/Resources/ScopeLink.icns" assets/ScopeLink.icns
/usr/libexec/PlistBuddy -c 'Print CFBundleIconFile' "$T/Scope Link.app/Contents/Info.plist"
sips -Z 160 "$T/Scope Link.app/Contents/Resources/ScopeLink.icns" -s format png --out "$T/sc-icon.png"
)
(cd engineering/scope-link
python3 -B - "$T" <<'PY'
from pathlib import Path
import sys,subprocess
s=Path('checks/check.sh').read_text().split('\n"$stage/LiveFeedChecks" "$scope_root/evidence')[0]
s=s.replace('scope_root="$(cd "$(dirname "$0")/.." && pwd)"','scope_root="$PWD"')
s=s.replace('"$scope_root"/app/BenchCommand.swift "$scope_root"/app/RunCommand.swift "$scope_root"/checks/*.swift','"$scope_root"/app/{BenchPanel,BenchLevel,BenchNotebook,OtherBenchChecks}.swift "$1/Preview.swift"')
s+='\n"$stage/LiveFeedChecks" "$1"\n'
subprocess.run(['bash','-c',s,'preview',sys.argv[1]],check=True)
PY
for name in "$T"/t05-*.png; do sips -Z 665 "$name" --out "$T/mini-$(basename "$name")"; done
)

python3 -B "$here/worksheet_mac.py" "$T"
