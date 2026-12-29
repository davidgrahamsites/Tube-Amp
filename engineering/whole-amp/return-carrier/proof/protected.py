"""Hash every editable B1 board, sheet, local library and rule before and after the carrier trial."""
from pathlib import Path
from hashlib import sha256
import json
import sys

D=Path(__file__).resolve().parents[1]
L=D.parent/'revision-b-layout'
OUT=D/'evidence/protected.json'
def identities():
    records={}
    for folder in ('wide-review/main','power-review/power','cad/reverb'):
        fs=sorted((L/folder).glob('*'))
        assert sum(f.suffix=='.kicad_pcb'for f in fs)==1
        for f in fs:
            if f.suffix in ('.kicad_pcb','.kicad_sch','.kicad_pro','.kicad_dru','.kicad_sym','.kicad_mod') or f.name.endswith('-lib-table'):
                records[str(f.relative_to(L))]=sha256(f.read_bytes()).hexdigest()
    return records
if __name__=='__main__':
    current=identities()
    if sys.argv[1:]==['--first'] and not OUT.exists():
        OUT.write_text(json.dumps(current,indent=1)+'\n')
    expected=json.loads(OUT.read_bytes())
    assert expected==current,sorted(k for k in set(current)|set(expected)if current.get(k)!=expected.get(k))
    print('protected.py',len(current),'files on 3 amplifier projects')
