"""Insert one current-limiting resistor in series with the midpoint buffer input."""
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
import sys,json
HERE=Path(__file__).resolve().parent
D=HERE.parent
PARENT=D/'revision-d'
sys.path.insert(0,str(PARENT))
import lands_d as prior
from lands_d import read,draw_b,base,LAND,URL
REFERENCES=prior.REFERENCES+('R17',)
BIAS='BIAS5'


def target():
    rows=prior.target()
    before=read(PARENT/'evidence/intent.json')
    assert before==base.native_map(rows) and rows['U1']['pins']['5']=='MID_RAW'
    part=deepcopy(rows['R6'])
    assert part['value']=='10k' and part['fields']['China code']=='C47115530'
    part['fields']['Carrier note']='Input current limit for U1 pin 5. Check turn-on, bias and noise.'
    part['pins']={'1':'MID_RAW','2':BIAS}
    rows['U1']['pins']['5']=BIAS
    rows['R17']=part
    after=base.native_map(rows)
    assert set(after)-set(before)=={'R17'} and len(after)==62
    assert {r for r,v in before.items() if after[r]!=v}=={'U1'}
    assert {**after['U1']['pins'],'5':'MID_RAW'}==before['U1']['pins']
    verify(after)
    return rows


def verify(rows):
    endpoints=lambda name:{f'{k}.{p}' for k,r in rows.items() for p,n in r['pins'].items() if n==name}
    assert endpoints('MID_RAW')=={'R1.2','R2.1','C2.1','R17.1'}
    assert endpoints(BIAS)=={'R17.2','U1.5'}
    assert sum(len(x['pins'])for x in rows.values())==147


def cover(sheet):
    draw_b.COVER(sheet)
    sheet.text(16,146,'T05-E    R17 limits current into U1 pin 5 only. Check every input transition. Retain the control holds.')


def equalizer(sheet):
    route=sheet.net
    intercept=[]
    def insert(name,*pts,**kw):
        if name=='MID_RAW' and 'U1.5' in pts:
            assert pts==((30,110),'U1.5') and not kw
            sheet.part('R17',55,110,horizontal=True)
            route(name,pts[0],'R17.1')
            route(BIAS,'R17.2','U1.5')
            sheet.label(BIAS,(58,110))
            intercept.append(pts)
        else:
            route(name,*pts,**kw)
    with patch.object(sheet,'net',insert):
        draw_b.plates.filter_page(sheet)
    assert len(intercept)==1
    sheet.text(16,149,'[FIT] Include the board in both filter banks. Select C6 and C9 after measuring R3 through R6.')
    sheet.text(16,155,'[CHECK] Keep C2 at R1 and R2. Check R17 during loss of the 15 V supply. Keep the board unpowered.')


def title(self,paper='A4'):
    return prior.title(self,paper).replace('(rev "T05-D")','(rev "T05-E")')


def draw(home):
    import seal_d
    seal_d.validate()
    assert D.parents[2] not in home.parents and home.name=='carrier-e'
    assert not list(home.glob('*.kicad_pcb'))
    data=target()
    (home/'intent.json').write_text(json.dumps(base.native_map(data),ensure_ascii=False,indent=1)+'\n')
    with patch.multiple(draw_b,cover=cover,title=title,contract=target,check=base.native_map,equalizer=equalizer):
        draw_b.run(home)
    pretty=home/(base.LIB+'.pretty')
    land=LAND+'.kicad_mod'
    (pretty/land).write_bytes((PARENT/'board'/pretty.name/land).read_bytes())
    with (pretty/'CONTEXT.md').open('a')as f:
        f.write('\n## RESI PTFR0603\n\nUse the [maker land](%s) at R3 through R6, R15 and R17. Check the 1.00 mm gap and 3.00 mm span at each pair.\n'%URL)
    print('lands_e.py',len(data),'references')


if __name__=='__main__':
    assert __debug__
    draw(Path(sys.argv[1]).resolve())
