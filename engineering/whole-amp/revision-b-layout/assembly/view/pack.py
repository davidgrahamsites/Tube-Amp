"""Export real KiCad meshes and vector layers into local offline viewer resources."""
import json,struct,os,base64,re,gzip,csv,itertools,tempfile,subprocess,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
DATA=BASE/'evidence'
CAD=BASE/'review'
CLI=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
LAYERS=('F.Cu','B.Cu','F.Mask','B.Mask','F.Silkscreen','B.Silkscreen')
TITLES={'direct':'Main · P1','main':'Main','power':'Power and Control','reverb':'Reverb','return':'T05 return carrier','panel':'Panel strip'}
NOTES={'direct':'P1 · Integral control connection','main':'B1-T · Tone, drive and feedback','power':'P1 · High voltage, heaters and control','reverb':'B1-T · Spring tank interface','return':'T05-K · Development carrier only','panel':'P1 · Direct control trial'}
def read(stem):return json.loads((DATA/(stem+'.json')).read_text())
def encode(b):return base64.b64encode(gzip.compress(b,compresslevel=7,mtime=0)).decode('ascii')
def invoke(command):
    proc=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if proc.returncode:raise RuntimeError(proc.stdout[-1250:])
def export(file,folder,mode):
    base=file.stem
    glb=folder/(base+'.glb')
    if mode=='--export':invoke([CLI,'pcb','export','glb','--no-board-body','-f','-o',str(glb),str(file)])
    layers={}
    for layer in LAYERS:
        path=folder/(base+'-'+layer+'.svg')
        if mode in ['--export','--layers']:
            invoke([CLI,'pcb','export','svg','--mode-single','--page-size-mode','2','--black-and-white',
                '--exclude-drawing-sheet','-l',layer,'-o',str(path),str(file)])
        svg=path.read_text()
        svg=svg[svg.index('<svg'):]
        svg=re.sub('<title>.*?</title>','',svg)
        assert 'href="http' not in svg and '<script' not in svg
        layers[layer]=encode(svg.encode())
    return glb.read_bytes(),layers
def verify(raw,parts):
    assert raw[:4]==b'glTF'
    meta=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    names=[x.get('name')for x in meta['nodes']if x.get('name')in parts]
    expected=sorted(k for k,v in parts.items()if v['kind']!='land')
    assert sorted(names)==expected,(set(expected)-set(names),set(names)-set(expected))
    assert not any('uri'in m for m in meta['buffers'])
    return dict(instances=len(expected),meshes=len(meta['meshes']),materials=len(meta['materials']))
def prepare(name,b,reviews,inventory,recipes,fit):
    desc={}
    for key,part in b['parts'].items():
        rec=inventory[key]
        shape=recipes.get(rec['key'],{})
        box=fit[key]['bounds'] if key in fit else None
        h=round(-box[2]-b['thickness'] if part['back']else box[5],2)if box else None
        lg=reviews['references'][key]
        desc[key]=dict(xy=part['xy'],angle=part['angle'],rear=part['back'],yard=part['yard'],legend=lg,
                 package=rec['package'],mpn=rec['mpn'],value=part['value'],kind=rec['kind'],key=rec['key'],
                 file=rec['file'] if rec['key']else '',height=h,
                 note=rec['omit']or shape.get('note','KiCad library shape. Confirm the part against its own drawing.'),
                 style=shape.get('style',''),grade=shape.get('basis','library'),fit=shape.get('fit',''),
                 nets=[[q['pin'],q['net'],*q['xy']]for q in part['pads'] if q['pin']])
    xmin,ymin,xmax,ymax=b['limits']
    ls=[round(xmin+.025,4),round(ymin+.025,4),round(xmax-.025,4),round(ymax-.025,4)]
    holes=[[q['xy'][0],q['xy'][1],*q['drill'],q['angle'],q['metal']] for p in b['parts'].values()for q in p['pads']if q['drill'][0]]
    bo=dict(name=TITLES[name],sub=NOTES[name],model=reviews['file'],limits=ls,foil=b['layers'],
            thickness=b['thickness'],outline=b['outline'],holes=holes,vias=b['vias'],parts=desc)
    return bo
def save(key,board_info,folder,mode):
    path=CAD/board_info['model']
    raw,layers=export(path,folder,mode)
    metrics=verify(raw,board_info['parts'])
    print(key,metrics,flush=True)
    payload={'design':board_info,'glb':encode(raw),'layers':layers}
    out=DATA/(key+'.js')
    out.write_text('window.boardPacket('+json.dumps(key)+','+json.dumps(payload,separators=(',',':'),ensure_ascii=False)+')\n')
    return {**metrics,'source':hashlib.sha256(path.read_bytes()).hexdigest(),'payload_sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
def pack(folder,mode):
    reviews=read('boards')
    native=read('native')['boards']
    # The B1-T reference stays in the review folder. Present the checked fit variant.
    fit_trial=read('power_fit')
    assert fit_trial['parent']==reviews['power']['sha256']
    assert hashlib.sha256((CAD/fit_trial['board']).read_bytes()).hexdigest()==fit_trial['sha256']
    reviews['power']['file']=fit_trial['board']
    for r in fit_trial['refs']:
        pads=native['power']['parts'][r]['pads']
        assert all(p['drill']==[fit_trial['baseline']]*2 for p in pads)
        for p in pads:p['drill']=[fit_trial['selected']]*2
    placed=read('power_case')
    assert placed['input']==fit_trial['sha256']
    native['power']['parts']['Q201']=placed['changed_part']
    dataset=read('models')
    fit=read('clearance')['sets']
    fit['power']['bodies'].update(placed['boxes'])
    single={'--power':'power','--reverb':'reverb','--panel':'panel'}.get(mode)
    report=read('render') if single else {}
    for n in TITLES:
        if single and n!=single:continue
        if n in ('panel','direct'):
            if not (DATA/(n+'_board.json')).exists():continue
            design=read(n+'_board')
        else:
            items={v['ref']:v for v in dataset['places'] if v['board']==n}
            design=prepare(n,native[n],reviews[n],items,dataset['models'],fit[n]['bodies'])
            if n=='power':
                for r in fit_trial['refs']:
                    info=design['parts'][r]
                    info['package']='TO220_3_Trial_D135'
                    info['note']=info['note'].replace('1.10 mm hole','1.35 mm trial hole')
                design['parts']['Q201']['note']+=' P1 moves Q201 1.25 mm toward J1102. The trial J1112 plug now clears the case by 1.37 mm.'
        report[n]=save(n,design,folder,'--export'if single else mode)
    (DATA/'render.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)>2:pack(Path(sys.argv[2]),sys.argv[1])
    else:
        with tempfile.TemporaryDirectory()as tmp:pack(Path(tmp),'--export')
