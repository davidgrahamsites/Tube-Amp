"""Read native panel connections back and bind the individual board to the viewer."""
from definition import *
import wx,pcbnew as k
sys.path.insert(0,str(BASE/'geometry'))
sys.path.insert(0,str(BASE/'view'))
from native import extract
from pack import prepare
from references import digest
def publish():
    ref=design()
    cases=json.loads((DATA/'panel_cases.json').read_text())
    path=CAD/(KEY+'.kicad_pcb')
    b=extract('panel',path)
    (DATA/'panel_native.json').write_text(json.dumps(b,sort_keys=True,separators=(',',':'))+'\n')
    assert len(b['parts'])==len(ref) and b['layers']==6 and b['thickness']==1.6
    labels={}
    items={}
    shapes={}
    pins={}
    heights={POT:cases[POT]["bounds"][5],PH:4.85,SOCKET:LENGTH}
    for name,p in b['parts'].items():
        q=ref[name]
        assert p['fp'].split(':')[-1]==q['package'] and p['back']==q['back']
        assert math.dist(q['xy'],p['xy'])<1e-5 and (q['angle']-p['angle'])%360==0
        nets={a['pin']:a['net']for a in p['pads']}
        assert nets=={a['pin']:a['net']for a in q['pads']},(name,nets)
        pins[name]=nets
        assert len(p['models'])==1 and p['legend'][0] and p['legend'][5]>=1 and p['legend'][6]>=.15
        labels[name]=p['legend']
        spec=q['package']
        fn='' if spec==PH else cases[spec]['file']
        if fn:
            assert digest(PKG/fn)==cases[spec]['sha256']
            assert p['models'][0]['file'].endswith(fn)
        else:assert p['models'][0]['available']
        items[name]=dict(key=spec if fn else '',file=fn,package=spec,mpn=q['mpn'],kind='trial' if fn else 'library',omit='')
        if fn:shapes[spec]=dict(note='',basis='trial',fit='hold')
    fit={name:dict(bounds=[0,0,-b['thickness']-heights[p['package']],0,0,heights[p['package']]])for name,p in ref.items()}
    record=prepare('panel',b,dict(references=labels,file=path.name),items,shapes,fit)
    for name,p in record['parts'].items():
        if name=='J901':
            p['note']='Custom trial with seven vacant positions. The stock connector has 20 contacts. Check the key, retention and voltage limits.'
        elif name=='J902':
            p['note']='Use the local 1.39 × 1.75 mm pads. Check the 0.75 mm finished holes. Route this plug to the expression reader. It cannot mate with the four-pin JR7 interface.'
        else:p['note']=ref[name]['role'].title()+'. Check taper, tab radius and voltage. The original solder-lug part does not fit.'
    packet=dict(sha256=digest(path),terminals=pins,labels=labels,contacts=sum(len(n)for n in pins.values()),
                identity_verified=True,release=False,thickness=b['thickness'],limits=b['limits'])
    (DATA/'panel_identity.json').write_text(json.dumps(packet,sort_keys=True,indent=2)+'\n')
    (DATA/'panel_board.json').write_text(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n')
    print('P1 native assignment',packet['contacts'],'terminals',len(labels),'IDs',b['limits'])
if __name__=='__main__':
    app=wx.App(False);publish()
