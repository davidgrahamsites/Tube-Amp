"""Replay the three fitted native projects. Keep full drill outputs in a disposable folder only."""
from pathlib import Path
import subprocess,json,hashlib,shutil,sys,os
D=Path(__file__).resolve().parent
L=D.parent
BASE=L/'mated-review'
E=D/'evidence'
BOARDS={'power':'PowerControl_B','main':'Main_B','reverb':'Reverb_B'}
CLI=os.getenv('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def receipt():
    r=read(L/'installed-heat/evidence/revised.json')
    assert not any(r[k]for k in ['hardware_verified','operation_authorized','release'])
    for b,stem in BOARDS.items():
        assert digest(BASE/b/(stem+'.kicad_pcb'))==r['boards'][b]['board_hash']
    return r
def run_all(t):
    r=receipt()
    job=t/'engineering/whole-amp/revision-b-layout/mated-review'
    assert not job.exists()and L.parents[2] not in t.parents
    shutil.copytree(BASE,job)
    for rel in ['../../revision-b/cad/library','../../../component-selection/footprints','../../libraries','../../three-board-layout/packages']:
        target=(job/rel).resolve()
        target.parent.mkdir(exist_ok=True,parents=True)
        target.symlink_to((BASE/rel).resolve(),target_is_directory=True)
    for key,s in BOARDS.items():
        def go(*args):
            a=subprocess.run([CLI,*args],cwd=job/key,text=True,capture_output=True)
            if a.returncode:raise RuntimeError((args,a.stderr,a.stdout))
        (job/key/'drl').mkdir()
        go('sch','export','netlist','--format','kicadxml','-o','pins.xml',s+'.kicad_sch')
        go('sch','erc','--severity-all','--format','json','-o','erc.json',s+'.kicad_sch')
        go('pcb','drc','--all-track-errors','--refill-zones','--schematic-parity','--severity-all','--format','json','-o','drc.json',s+'.kicad_pcb')
        go('pcb','export','drill','--format','excellon','--drill-origin','absolute','--excellon-units','mm',
           '--excellon-zeros-format','decimal','--excellon-oval-format','alternate','--excellon-separate-th','-o','drl/',s+'.kicad_pcb')
        a=read(job/key/'drc.json');b=read(job/key/'erc.json')
        print(key,len(b['sheets']),sum(len(p['violations'])for p in b['sheets']),[len(a[k])for k in ('violations','unconnected_items','ignored_checks','schematic_parity')],str(a['violations'][:1])[:300],flush=True)
    return job
if __name__=='__main__':
    assert __debug__
    print(run_all(Path(sys.argv[1]).resolve()))
