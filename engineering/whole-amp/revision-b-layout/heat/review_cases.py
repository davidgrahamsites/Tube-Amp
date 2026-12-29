"""Select B1 reference loads by electrical identity. Keep all other heat trials outside these cases."""
from pathlib import Path
from collections import Counter
from mesh import read,sha,E

LINES={187:108,251:120,102:132,134:198,315:220,379:235.4,443:242,
       325:220,453:242,0:132,272:220,400:242}
IDLE={0,272,400}
HOT=(187,251,102,134,315,379,443)
TAGS=('187','251','0-quiet-64','102-quiet-64','102-half-64','102','102-drive-64',
      '134','272-quiet-64','325-quiet-64','325-half-64','325-clean-64','325','325-fine',
      '315','325-drive-64','325-drive-128','379','400-quiet-64','453-quiet-64','453-half-64',
      '453','443','453-drive-64')
PROOF=E/'thermal-envelope-target-1.json'


def reference():
    base=read(PROOF)
    assert not base['hardware_verified']and not base['release']and base['mm']==1
    rows=base['cases']
    assert len(rows)==464 and len(TAGS)==len(set(TAGS))==24
    for i,line in LINES.items():
        assert rows[i]['line_V']==line and rows[i]['index']==i
        assert rows[i]['mode']==('idle'if i in IDLE else 'expansion_stress')
        if i in HOT:
            top=max(r['j_C']['U4']for r in rows if r['line_V']==line)
            assert abs(rows[i]['j_C']['U4']-top)<1.e-6
    return rows


def validate(source,profiles):
    assert set(source)==set(TAGS)
    groups=Counter()
    for tag,z in source.items():
        c=z['circuit']
        i=c['index']
        assert c['line_V']==LINES[i]and i==int(tag.split('-')[0])
        assert c['mode']==profiles[i]['mode'] and c['auxiliary']==profiles[i]['rectifier']
        name=c['amplifier']
        n=c['steps']
        text=str(i)+('-fine'if n==256 else'')if name=='reference'else f'{i}-{name}-{n}'
        assert tag==text
        groups[c['line_V'],name,n]+=1
    assert len(groups)==19
    for idle,full in ((0,102),(272,325),(400,453)):
        a,b=[source[f'{i}-quiet-64']['circuit']for i in (idle,full)]
        assert a['fixture']==b['fixture'] and a['auxiliary']!=b['auxiliary']
        assert (a['mode'],b['mode'])==('idle','expansion_stress')
    for a,b in (('315','325'),('443','453')):
        x,y=source[a]['circuit'],source[b]['circuit']
        assert x['fixture']==y['fixture']and x['auxiliary']!=y['auxiliary']
    return dict(reference=sha(PROOF),selector=sha(Path(__file__)),waveforms=len(groups),
          supply_indices=sorted(LINES),hot=list(HOT),idle=sorted(IDLE))
