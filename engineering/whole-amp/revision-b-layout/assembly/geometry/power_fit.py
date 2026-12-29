"""Compare TO-220 holes. Change nine holes and move Q201 in the separate P1 trial."""
import copy,json,math,os,re,sys,shutil,spacing
from pathlib import Path
from references import OUT,digest
from registry import REVIEW
OLD=REVIEW/'PowerControl_B.kicad_pcb'
TRIAL=REVIEW/'PowerControl_P1.kicad_pcb'
PIN={'U5':(.88,.70,'L78'),'U7':(.94,.56,'NDE'),'Q201':(.90,.60,'FQP')}
PAT='TO-220-3_Vertical'
SELECT=1.35
NAME='TO220_3_Trial_D135'
LIB=REVIEW/'Renegade_P1.pretty'
LOCAL=LIB/(NAME+'.kicad_mod')
ROOT=Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))
LINK=ROOT/'Package_TO_SOT_THT.pretty'/(PAT+'.kicad_mod')
def compare():
    native=json.loads((OUT/'native.json').read_text())['boards']['power']
    data={}
    for designator,(a,b,ref)in PIN.items():
        pads=native['parts'][designator]['pads']
        assert len(pads)==3 and all(p['drill']==[1.1,1.1] and min(p['size'])==1.905 for p in pads)
        d=math.hypot(a,b)
        trials=[]
        for dia in (1.1,1.2,1.25,1.3,1.35,1.4):
            trials.append(dict(diameter=dia,nominal_gap=dia-d,min_gap=dia-.08-d,
                  ideal_ring_at_max_hole=(1.905-dia-.13)/2,ring=(1.905-dia)/2,
                  comparison=dia-.08-d>=.10 and (1.905-dia-.13)/2>=.20))
        assert SELECT in {r['diameter']for r in trials if r['comparison']}
        data[designator]=dict(section_max=[a,b],width_over_corners=d,source=ref,trials=trials)
    assert set.intersection(*[{v["diameter"]for v in r["trials"]if v["comparison"]}for r in data.values()])=={SELECT}
    return data
def prepare():
    initial=OLD.read_text()
    library=LINK.read_text()
    assert library.count('(drill 1.1)')==3
    library=library.replace('"' +PAT+'"','"'+NAME+'"').replace('(drill 1.1)',f'(drill {SELECT})')
    library=re.sub(r'\(descr ".*?"\)', '(descr "P1 placement trial. Upright TO-220, 1.35 mm plated hole. Check formed lead limits.")',library)
    groups=initial.split('\n\t(')
    sites=[]
    for i,g in enumerate(groups):
        if not g.startswith('footprint "Package_TO_SOT_THT:'+PAT+'"'):continue
        ref=re.search(r'\(property "Reference" "([^"]+)"',g).group(1)
        assert ref in PIN and g.count('(drill 1.1)')==3,ref
        sites.append(ref)
        groups[i]=g.replace('Package_TO_SOT_THT:'+PAT,'Renegade_P1:'+NAME,1).replace('(drill 1.1)',f'(drill {SELECT})')
    assert sorted(sites)==sorted(PIN)
    board='\n\t('.join(groups).replace('(rev "B1-T")','(rev "P1 fit trial")')
    assert board.replace('Renegade_P1:'+NAME,'Package_TO_SOT_THT:'+PAT).replace('(rev "P1 fit trial")','(rev "B1-T")').count('(drill 1.1)')==initial.count('(drill 1.1)')-9
    settings=json.loads(OLD.with_suffix('.kicad_pro').read_text())
    assert not settings['board']['design_settings']['drc_exclusions']
    settings['meta']['filename']=TRIAL.with_suffix('.kicad_pro').name
    LOCAL.write_text(library)
    TRIAL.write_text(spacing.route(board,spacing.OFFSET))
    TRIAL.with_suffix('.kicad_pro').write_text(json.dumps(settings,indent=2,ensure_ascii=False)+'\n')
    shutil.copyfile(OLD.with_suffix('.kicad_dru'),TRIAL.with_suffix('.kicad_dru'))
def readback():
    raw=TRIAL.read_text()
    # The native rule check must use the same pad shapes and all the old connections.
    groups=raw.split('\n\t(')
    count=0
    for j,g in enumerate(groups):
        if not g.startswith('footprint "Renegade_P1:'+NAME+'"'):continue
        assert g.count(f'(drill {SELECT})')==3
        groups[j]=g.replace('Renegade_P1:'+NAME,'Package_TO_SOT_THT:'+PAT,1).replace(f'(drill {SELECT})','(drill 1.1)')
        count+=3
    assert count==9
    assert '\n\t('.join(groups).replace('(rev "P1 fit trial")','(rev "B1-T")')==spacing.route(OLD.read_text(),spacing.OFFSET)
    assert LOCAL.read_text().count(f'(drill {SELECT})')==3
    return dict(board=TRIAL.name,sha256=digest(TRIAL),parent=digest(OLD),library=digest(LOCAL),source=digest(LINK),pads=count,refs=compare(),
       placement=spacing.study(),baseline=1.1,selected=SELECT,unit='mm',tolerance=[-.08,.13],source_url='https://jlcpcb.com/capabilities/Capabilities?type=1',
       targets=dict(minimum_diameter_clearance=.10,minimum_centered_ring=.20),
       limits='Trial targets. Check hole position, lead spacing and form, plating, solder fill, drill registration, annular ring and heat sink stack separately.',
       physical=False,approved=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    if sys.argv[1:]:prepare()
    receipt=readback()
    path=OUT/'power_fit.json'
    result=json.dumps(receipt,indent=2,sort_keys=True)+'\n'
    if sys.argv[1:]:path.write_text(result)
    assert path.read_text()==result
    for ref,case in receipt['refs'].items():
        print(ref,'max section',round(case['width_over_corners'],5),'minimum gap',round(case['trials'][4]['min_gap'],5))
