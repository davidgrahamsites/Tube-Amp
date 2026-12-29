"""Read the frozen H layout. Derive shunts from the routed copper and native pad map."""
import json
import math
import sys
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent
H=HERE.parent/'feedback-layout'
E=H/'evidence'
BASE=HERE.parent/'stability-review'
OLD=BASE/'evidence/results.json'
_paths=sys.path[:]
try:
    sys.path.insert(0,str(BASE))
    import board as g
    import analysis
finally:
    sys.path[:]=_paths
assert Path(g.__file__).resolve()==BASE/'board.py' and Path(analysis.__file__).resolve()==BASE/'analysis.py'
read=g.read
digest=g.digest
BANKS={'C6':'18p','C9':'47p'}
NETS=g.NETS+('FB','COMP','ACIN','AC_ON','PRE_LINP','PRE_LINN','LINP','LINN')
NEW={'R219':('499','EQMID','FB'),'R220':('499','FB','COMP'),'C148':('2.2n','COMP','GND')}


def evidence():
    seal=read(E/'seal.json')
    assert seal['revision']=='T05-H' and seal['hold'] and not any(seal[k] for k in
        ('operation_authorized','release','hardware_verified','order'))
    for key,folder in [('files',H/'board'),('inputs',HERE.parent),('evidence',E)]:
        for name,check in seal[key].items():
            assert digest(folder/name)==check,name
    old=read(OLD)
    for name,check in old['files'].items():
        assert digest(g.WHOLE/name)==check,name
    parts=read(E/'identity.json')['components']
    pcb=json.loads((E/'copper.js').read_text().split('=',1)[1].strip().rstrip(';'))
    route=read(E/'feedback.json')
    assert pcb['hash']==route['layout']==seal['files']['T05_Return.kicad_pcb']
    assert route['source_approximation']==digest(BASE/'board.py')
    original=g.board()
    assert set(parts)==set(original)|set(NEW)
    for ref,row in parts.items():
        if ref in NEW:
            assert (row['value'],*g.ports(parts,ref))==NEW[ref]
            product=read(E/('34318.json' if ref=='C148' else '921770.json'))['record']
            assert row['fields']['Trial part']==product['productModel']
            assert ('±5%' if ref=='C148' else '±0.1%') in product['productName']
        else:
            prev=original[ref]
            assert prev['value']==row['value']
            assert row['pins']==(dict(prev['pins'],**{'6':'FB'}) if ref=='U1' else prev['pins'])
        if ref in g.PASSIVES+['U1','U2','K1','K2','K3','K4'] or ref in NEW:
            assert pcb['parts'][ref]['pins']==row['pins']
    assert parts['C6']['fields']['Trial part']=='0603CG180F500NT'
    assert parts['C9']['fields']['Trial part']=='TCC0603COG470F500CT'
    assert parts['R17']['value']=='10k' and g.ports(parts,'R17')==['MID_RAW','BIAS5']
    shunts=area(pcb)
    for key,datum in route['paths'].items():
        assert abs(shunts[key]['area_pF']-datum['plane_pF'])<1e-8,key
        assert datum['holes']==shunts[key]['vias']
    return parts,shunts,old


def area(pcb):
    stack=read(g.E/'geometry.json')['stack_mm']
    distance={layer:stack[i][2] for layer,i in [(0,1),(2,3),(5,11),(7,13)]}
    data={}
    for net in NETS:
        spans=[(z,w*math.dist(a,b)) for n,z,w,a,b in pcb['tracks'] if n==net]
        pads=[(7 if row['pose'][3:]==['B'] else 0,w*h) for row in pcb['parts'].values()
              for pin,x,y,w,h,*_ in row['pads'] if row['pins'].get(pin)==net]
        assert len(pads)>=2,net
        data[net]=dict(pad_mm2=sum(a for _,a in pads),trace_mm2=sum(a for _,a in spans),
            vias=sum(1 for row in pcb['vias'] if row[0]==net),
            area_pF=.0088541878128*4.2*sum(a/distance[z] for z,a in pads+spans))
    return data


def fixture(parts,shunts,state,*,match=False,r17=10000,fb=None,factors=(1.,1.,1.)):
    """Build the H fixture from its values. Retain pin 6 on FB under all substitutions."""
    va,vp,heavy,source=state
    pf={n:r['area_pF'] for n,r in shunts.items()}
    if fb is not None:
        pf['FB']=fb/(2 if heavy else 1)
    lines=g.fixture(parts,pf,va,vp,source,heavy)
    lines[0]='T05-H local return stability'
    lines.append(f'.nodeset v(xa.clamp)={vp/2} v(xb.clamp)={vp/2}')
    values={'R17':str(r17)}
    if not match:
        values.update(BANKS)
    for i,line in enumerate(lines):
        tok=line.split()
        if tok[0] in values:
            lines[i]=' '.join(tok[:-1]+[values[tok[0]]])
    for ref,scale in zip(NEW,factors):
        a,b=g.ports(parts,ref)
        value=parts[ref]['value']
        unit='n' if value.endswith('n') else ''
        number=float(value.rstrip('n'))*scale
        lines.append(f'{ref} {a} {"0" if b=="GND" else b} {number:.10g}{unit}')
    return lines


def sources(*scripts):
    paths=[E/name for name in ('seal.json','feedback.json','identity.json','copper.js','geometry.json',
                              '34318.json','921770.json')]
    paths += [H/'board/T05_Return.kicad_pcb',OLD,BASE/'evidence/controls.json',
              BASE/'solver.py',BASE/'board.py',BASE/'analysis.py',g.E/'geometry.json',
              g.WHOLE/'effects-loop/tools/loop_probe.py',g.WHOLE/'tools/spice_runtime.py',
              HERE/'layout.py',HERE/'probe.py']
    paths += [HERE/name for name in scripts]
    return {str(p.relative_to(g.WHOLE)):digest(p) for p in paths}

