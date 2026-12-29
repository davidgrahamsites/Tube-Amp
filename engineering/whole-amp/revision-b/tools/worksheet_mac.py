"""Record checks for the isolated worksheet build without starting the application."""
from hashlib import sha256
from pathlib import Path
import json
import plistlib
import subprocess
import sys

REV=Path(__file__).resolve().parents[1]
SCOPE=REV.parents[1]/'scope-link'


def main(scratch):
    artifact=scratch/'Scope Link.app'
    plist=plistlib.loads((artifact/'Contents/Info.plist').read_bytes())
    assert plist['CFBundleIdentifier']=='local.renegade.scopelink'
    icon=plist['CFBundleIconFile']
    assert icon=='ScopeLink.icns'
    resource=artifact/'Contents/Resources'/icon
    assert resource.read_bytes()==(SCOPE/'assets'/icon).read_bytes()
    subprocess.run(['codesign','--verify','--deep','--strict',str(artifact)],check=True)
    passing=(scratch/'offline').read_text().splitlines()
    assert not any('FAIL' in l for l in passing)
    assert any(l.startswith('PASS bench') and 'legacy' in l for l in passing)
    assert all((scratch/f't05-{i}.png').stat().st_size>8000 for i in (0,1,2,5))
    names=['app/BenchPanel.swift','app/BenchLevel.swift','bench/ReadingBounds.swift',
           'bench/BenchRun.swift','bench/BenchReport.swift','checks/BenchChecks.swift','build/Info.plist',
           'assets/ScopeLink.icns']
    d=dict(hardware_verified=False,installed_by_check=False,application_launched=False,
           source_sha256={n:sha256((SCOPE/n).read_bytes()).hexdigest() for n in names},
           build=plist['CFBundleVersion'],test_cases_reported=sum(l.startswith('PASS') for l in passing),
           isolation='Use a scratch destination. Verify ad hoc signature, icon bytes and four offscreen panels with a separate example store. No active window or USB device used.',
           transcript=[l for l in passing if l.startswith('PASS')])
    (REV/'evidence/worksheet-mac.json').write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n')
    print(d['build'],d['test_cases_reported'])


if __name__=='__main__':
    main(Path(sys.argv[1]))
