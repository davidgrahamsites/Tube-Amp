"""Test a supplier-specific U210 variant on a temporary board. Never promote the variant."""
from plot import *
from tempfile import TemporaryDirectory
from hashlib import sha256
from collections import Counter
import shutil,sys,uuid
from lands import lead_shapes,planar
from transfer import coordinates,drills
from films import openings
from loopviz.io.base import load_board
LIB=BASE.parent/'teardrop-review'/'library'/'Renegade_B1.pretty'
PAD=re.compile(r'(?ms)^\t\t\(pad "(\d+)" smd roundrect.*?^\t\t\)')
NAME='RHF0024A_trial_025'
def update(s,is_board):
    changed=[]
    def remake(m):
        v=m[0]
        if not ('"F.Paste"'in v and '"F.Mask"'in v and '"F.Cu"'in v):return v
        k=m[1]
        location=re.search(r'\(at [^)]+\)',v)[0]
        size=re.search(r'\(size [^)]+\)',v)[0]
        assert size in ('(size 0.6 0.24)','(size 0.24 0.6)')and '(roundrect_rratio 0.2)'in v
        changed.append(int(k))
        mark=''
        if is_board:mark='(uuid "'+str(uuid.uuid5(uuid.NAMESPACE_DNS,'Renegade-test-U210-paste-'+k))+'")'
        paste=f'(pad "" smd roundrect {location} {size} (layers "F.Paste") (roundrect_rratio 0.2) {mark})'
        return v.replace(' "F.Paste"','').replace(size,size.replace('.24','.25'))+'\n'+paste
    if is_board:
        i=s.index('(property "Reference" "U210"')
        a=s.rindex('\t(footprint ',0,i)
        z=s.index('\n\t)',i)
        raw=s[a:z].replace('Renegade_B1:RHF0024A','Renegade_Test:'+NAME)
        value=s[:a]+PAD.sub(remake,raw)+s[z:]
    else:
        value=re.sub(r'(?m)^\(pad "(\d+)" smd roundrect.*$',remake,s.replace('(footprint "RHF0024A"','(footprint "'+NAME+'"'))
    assert sorted(changed)==list(range(1,25)),changed
    return value

def run(tmp):
    original=REVIEW/'PowerControl_P1.kicad_pcb'
    path=tmp/original.name
    path.write_text(update(original.read_text(),True))
    local=tmp/'Test.pretty';local.mkdir()
    ref=LIB/'RHF0024A.kicad_mod'
    (local/(NAME+'.kicad_mod')).write_text(update(ref.read_text(),False))
    table=(REVIEW/'fp-lib-table').read_text().replace('${KIPRJMOD}',str(REVIEW)).strip()
    table=table[:-1]+' (lib (name "Renegade_Test") (type "KiCad") (uri "${KIPRJMOD}/Test.pretty") (options "") (descr "Temporary U210 comparison"))\n)'
    (tmp/'fp-lib-table').write_text(table)
    for suf in ('.kicad_pro','.kicad_dru'):shutil.copyfile(original.with_suffix(suf),path.with_suffix(suf))
    d=tmp/path.stem
    work(path,d)
    test=load_board(path)
    outline=planar(test,path)
    shapes=lead_shapes(d,test)['U210']
    front=openings(d,'F',list(test.pads()),test.vias)
    assert not front['outside'] and not front['via_paste'] and not front['narrow_mask_bounds']
    assert shapes['mask']['0.2500 × 0.6000']==24 and shapes['paste']['0.2400 × 0.6000']==24
    print('Side pads and original stencil',shapes,flush=True)
    pos=coordinates(d,test)
    raw=(d/'points.csv').read_bytes()
    marker=('"'+NAME+'"').encode()
    assert raw.count(marker)==1 and b'"U210","TPS26601RHFR",'+marker in raw
    restored=sha256(raw.replace(marker,b'"RHF0024A"')).hexdigest()
    baseline=json.loads((EVIDENCE/'production.json').read_bytes())['files'][original.stem]['placement']
    assert dict(pos,sha256=restored)==baseline
    holes=drills(d,test,8)
    report=tmp/'trial.json'
    command=[CLI,'pcb','drc','--refill-zones','--severity-all','--format','json','-o',str(report),str(path)]
    run=subprocess.run(command,capture_output=True,text=True)
    if run.returncode:raise RuntimeError(run.stdout+run.stderr)
    inspect=json.loads(report.read_bytes())
    issues=inspect['violations']
    print('U210 trial',Counter(i['type']for i in issues),str(issues)[:330],flush=True)
    assert not inspect['ignored_checks']and not inspect['unconnected_items']
    digest=lambda p:sha256(p.read_bytes()).hexdigest()
    return dict(source=digest(original),base_footprint=digest(ref),trial=digest(path),temporary=True,nominal_change_mm=.01,
      geometry=shapes,minimum_unrelated=outline['smd_different_net_minimum'],stencil=front['stencil'],paste_count=front['paste_count'],
      closest_ink=front['print']['minimum_within_08'],outside=front['outside'],placement=pos,placement_with_original_name=restored,holes=holes,opens=0,
      drc=Counter(i['type']for i in issues),kicad=inspect['kicad_version'],evidence=[{'type':v['type'],'issue':v['description']}for v in issues[:10]],
      release=False,adopted=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    with TemporaryDirectory() as folder:row=run(Path(folder))
    p=EVIDENCE/'u210_trial.json'
    text=json.dumps(row,indent=1,sort_keys=True,ensure_ascii=False)+'\n'
    if '--save'in sys.argv:p.write_text(text)
    assert p.read_text()==text
