"""T05-D. Keep the C circuit. Fit the 5.49 kΩ and 10 kΩ 10 ppm/K trial parts."""
from pathlib import Path
from unittest.mock import patch
import json,sys

HERE=Path(__file__).resolve().parent
D=HERE.parent
C=D/'revision-c'
sys.path.insert(0,str(C))
import lands_c as parent
from lands_c import base,read,LAND,URL
import draw_b

REFERENCES=('R3','R4','R5','R6','R15')
GRADES={'R5':('C2692805','PTFR0603B5K49N9','0.1%'),'R6':('C47115530','PTFR0603A10K0N9','0.05%')}


def target():
    parts=parent.target()
    old=read(C/'evidence/intent.json')
    assert old==base.native_map(parts)
    offers=read(D/'resistor-grade/offers.json')['offers']
    for ref,(code,part,grade) in GRADES.items():
        offer,=[x for x in offers if x['product']['productCode']==code]
        assert offer['product']['productModel']==part and offer['url'].startswith('https://item.szlcsc.com/')
        row=parts[ref]
        row['footprint']=base.LIB+':'+LAND
        row['datasheet']=URL
        row['fields']={'Trial part':part,'China code':code,
                       'Carrier note':f'Purchase grade {grade}, 10 ppm/K. Check installed resistance.'}
    expected=base.native_map(parts)
    assert len(expected)==61 and {k for k,v in old.items() if v!=expected[k]}==set(GRADES)
    assert {k for k,v in old.items() if v['footprint']!=expected[k]['footprint']}=={'R5'}
    for r in GRADES:
        assert old[r]==dict(expected[r],footprint=old[r]['footprint'],fields=old[r]['fields'])
    return parts


def cover(sheet):
    draw_b.COVER(sheet)
    sheet.text(16,146,'T05-D    Check R5 and R6 after soldering. Retain the control limits. Keep the high winding off this board.')


def equalizer(sheet):
    draw_b.plates.filter_page(sheet)
    sheet.text(16,149,'[FIT] Include the board in both filter banks. Select C6 and C9 after measuring R3 through R6.')


def title(self,paper='A4'):
    s=draw_b.CONTENTS(self,paper)
    assert '(rev "T05-A")' in s
    return s.replace('(rev "T05-A")','(rev "T05-D")')


def draw(home):
    import seal_c
    seal_c.validate()
    assert D.parents[2] not in home.parents and home.name=='carrier-d'
    assert not list(home.glob('*.kicad_pcb'))
    rows=target()
    (home/'intent.json').write_text(json.dumps(base.native_map(rows),ensure_ascii=False,indent=1)+'\n')
    with patch.multiple(draw_b,cover=cover,title=title,contract=target,check=base.native_map,equalizer=equalizer):
        draw_b.run(home)
    pretty=home/(base.LIB+'.pretty')
    (pretty/(LAND+'.kicad_mod')).write_text(parent.footprint())
    assert (pretty/(LAND+'.kicad_mod')).read_bytes()==(C/'board'/pretty.name/(LAND+'.kicad_mod')).read_bytes()
    with (pretty/'CONTEXT.md').open('a')as f:
        f.write('\n## Five RESI PTFR0603 locations\n\nMatch R3 through R6 and R15 to the [maker drawing]('+URL+'). Read the 3.00 mm outside span, 1.20 mm width and 1.00 mm inside gap. Use the same pad shape at all five locations.\n')
    assert len(list(home.glob('*.kicad_sch')))==5
    print('lands_d.py',len(rows),'references and five PTFR footprints.')


if __name__=='__main__':
    assert __debug__
    draw(Path(sys.argv[1]).resolve())
