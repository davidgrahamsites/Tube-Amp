"""Read KiCad and write short-lived diagnostic plots to a private directory."""
from pathlib import Path
import os,json,subprocess,re
BASE=Path(__file__).resolve().parents[1]
EVIDENCE=BASE/'evidence'
REVIEW=BASE/'review'
CLI=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
def work(path,target):
    def call(fmt,*args):
        raw=subprocess.run([CLI,'pcb','export',fmt,*args,str(path)],capture_output=True,text=True)
        if raw.returncode:raise RuntimeError(raw.stdout+'\n'+raw.stderr)
    target.mkdir(exist_ok=True)
    layers=re.findall(r'^\s*\(\d+ "((?:F|B|In\d+)\.Cu)"',path.read_text(),re.M)
    assert len(set(layers))in [4,6,8]and len(set(layers))==len(layers),layers
    spec=layers+['Edge.Cuts']+[s+'.'+k for s in 'FB'for k in ['Mask','Paste','Silkscreen']]
    call('gerbers','--no-protel-ext','--precision','6','-l',','.join(spec),'-o',str(target))
    call('drill','--format','excellon','--excellon-units','mm','--excellon-separate-th','-o',str(target)+'/')
    call('pos','--units','mm','--format','csv','-o',str(target/'points.csv'))
    call('ipcd356','-o',str(target/'test.net'))
    return len(layers)
