"""Record real KiCad board checks on disposable copper edits."""
from pathlib import Path
import json
import sys
from subprocess import run
import board
import button_path
import native as n
import pour

PAIRS={'main':('In2.Cu','In3.Cu'),'power':('In3.Cu','In5.Cu'),'reverb':('In1.Cu','In2.Cu')}
U=board.HERE/'evidence'
KEYS=['main','reverb','power','tap']


def inputs(key):
    paths=[Path(m.__file__)for m in (board,n,button_path,pour)]+[Path(__file__)]
    for tag in {'main',('power' if key=='tap'else key)}:
        path=board.L/board.SOURCES[tag][0]
        paths+= [path.with_suffix(x)for x in ('.kicad_pcb','.kicad_pro','.kicad_dru')]+[path.parent/'fp-lib-table']
    return {str(p.relative_to(board.W)):board.digest(p)for p in sorted(paths)}


def perform(key):
    d=board.Board('power' if key=='tap'else key)
    txt=d.files[0].read_text()
    if key=='tap':
        trial=button_path.draw(txt)
        return dict(source=pour.project(txt),reroute=n.execute(d,trial,True,pour.project))
    plain=n.execute(d,txt)
    print('control',key,plain,flush=True)
    assert not plain['opens']and not plain['findings']
    layers=PAIRS[key]
    trial=n.remove(txt,layers)
    cut=n.execute(d,trial)
    data=dict(plain=plain,clear=list(layers),cut=cut)
    if key=='reverb':
        data['direct']=n.execute(d,n.direct(txt,True),True)
        source=(board.L/(board.SOURCES['main'][0]+'.kicad_pcb')).read_text()
        data['pad']=n.execute(d,n.pad_test(txt,source),True)
    return data


def verify(key):
    receipt=board.read(U/(key+'-cad.json'))
    assert receipt['source']==inputs(key) and not receipt['hardware_verified'] and not receipt['release']
    out=receipt['tests']
    if key=='tap':
        assert out['source']['vias']==79
        assert out['reroute']['inspection']['vias']==78
        assert out['reroute']['inspection']['active_vias']==[list(button_path.VIA)]
    else:
        assert out['plain']==dict(opens=0,findings={})
        assert out['clear']==list(PAIRS[key]) and out['cut']['opens']>0
        if key=='reverb':
            for k in ('direct','pad'):assert out[k]['findings']['shorting_items']>0
    return receipt


def launch(key):
    assert key in KEYS
    if '--run'in sys.argv:
        print('run_cad.py',key,flush=True)
        refs=inputs(key)
        version=run([n.CLI,'version'],check=True,capture_output=True,text=True).stdout.strip()
        result=dict(source=refs,kicad_version=version,tests=perform(key),hardware_verified=False,
             release=False,flags=n.FLAGS+(['--refill-zones','--save-board']if key=='tap'else []))
        assert refs==inputs(key)
        (U/(key+'-cad.json')).write_text(json.dumps(result,indent=1,allow_nan=False,sort_keys=True)+'\n')
    rec=verify(key)
    row=rec['tests']
    print('run_cad.py',key,row.get('cut',{}),row.get('reroute',{}).get('findings',{}),flush=True)


if __name__=='__main__':
    selected=[k for k in sys.argv[1:] if k in KEYS]
    for item in selected or KEYS:launch(item)
