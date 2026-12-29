"""Repeat a discrepant transient in a separate cache using the same five voltage probes."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import platform
import shunt_gap as gap
import onset

def run(folder,line,period,steps):
    machine=platform.machine()
    assert machine in ('arm64','x86_64')
    dest=folder/'processor'/machine
    dest.mkdir(parents=True,exist_ok=True)
    setup=gap.trimmed
    def same(_,v,n):return setup(folder,v,n)
    print('processor_gap.py',machine,sys.version.split()[0],line,period,steps,flush=True)
    with patch.object(gap,'trimmed',same):gap.save(dest,line,period,steps)
    path=dest/f'gap-{line}-{period}-{steps}.json'
    rec=gap.read(path)
    source=folder/path.name
    prior=gap.read(source)
    for k in ['parent','fixture','steps','onset_s','end_s','line_V','hz','envelope_source']:
        assert rec[k]==prior[k],k
    assert not rec['release'] and not rec['hardware_verified']
    result=onset.run(dest,line,period,steps)
    old,=[c for c in gap.read(gap.SPACING)['runs'] if (c['line_V'],c['period_ms'],c['steps'])==(line,period,steps)]
    meta=dict(architecture=machine,python=sys.version.split()[0],
              library=gap.sha(Path('/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib')),
              adapter=gap.sha(Path(gap.__file__)),run=gap.sha(Path(__file__)),samples=rec['samples'],
              matches_archive=result['sha256']==old['sha256'],replayed=result,release=False,hardware_verified=False)
    out=dest/f'comparison-{line}-{period}-{steps}.json'
    out.write_text(json.dumps(meta,allow_nan=False,indent=1)+'\n')
    print('processor_gap.py',machine,rec['samples'],old['sha256'],result['sha256'],flush=True)

if __name__=='__main__':
    for job in sys.argv[2:]:run(Path(sys.argv[1]),*map(int,job.split(':')))
