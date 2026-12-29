"""Produce display polylines from verified cubic data. Clearance calculations live elsewhere."""
from pathlib import Path
import json,sys
import numpy as np
PARENT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PARENT/'clearance'))
from routes import load,read,HERE
from surfaces import E
from sources import digest
from fanout import shape
from focus import focus
from jumpers import local
from inspect_points import places
from branches import CUT,COVER12

FIXED={'AC':('branch','LRS'),'DC1':('LRS','proof'),'DC2':('LRS','proof'),
       'FG':('LRS','FG bond'),'PE':('IEC','PE'),
       'H1':('T1','ballast'),'H2':('ballast','V6'),'H3':('V6','V5')}


def line(u):
    n=5 if 'lo' in u else 6
    return np.vstack((u['c'][::n,0],u['c'][-1,3])).round(4).tolist()

def terminal(s):
    return s['port']+(' · '+', '.join(map(str,s['pins'])) if s['pins'] else '')


def display():
    cfg,p,t,rows=load()
    a=read(E/'routes.json')
    b=read(E/'bands.json')
    c=read(E/'landings.json')
    assert a['files']['controls.json']==digest(HERE/'controls.json')
    for d in (b['design'],c['inputs']):assert d['routes.json']==digest(E/'routes.json')
    assert b['full']['matched']==144 and len(c['pins'])==14
    pairs={k:(v,z)for k,v,z in shape(p,rows)}
    wires={}
    for r in rows:
        k=r['key']
        d=dict(group=r['group'],mm=round(float(r['hi'].sum()),2),
              od=round(r['r']*2-1,3),path=line(r))
        if k not in FIXED:
            rec=a['flexible'][k]
            w=b['full']['routes'][k]
            d.update(ends=list(map(terminal,r['sides'])),leads=r['leads'],
              bend=[round(rec[n],3) for n in ('bend_mm','need_mm')],
              near=rec['near'],gap=round(rec['min_mm'],4),
              bands=[],length_ok=False)
            for j in w['indices']:
                m=np.r_[0,r['hi'].cumsum()]
                pos=m[j]+np.array([-1,0,1])*w['width_mm']/2
                path=np.vstack((r['c'][:,0],r['c'][-1,3]))
                curve=np.stack([np.interp(pos,m,z)for z in path.T],axis=1)
                d['bands'].append([round(d['od']+.002+2*w['radial_mm'],3),curve.round(4).tolist()])
            if k in pairs:
                d['tails']=[[z['r']*2,line(z),z['key'],c['pins'][z['key']]['net']]for z in pairs[k][1]]
        else:
            d['ends']=list(FIXED[k])
        wires[k]=d
    # Use the installed bodies, not the larger removal and tooling volumes.
    solids=[[k,v]for k,a in p['pieces'].items()for v in a if k!='split']
    solids.extend(['J1102 cover',s] for s in CUT)
    solids.append(['J1101 cover',COVER12])
    solids.extend([['rail',s] for s in p['rails']])
    solids.append(['tabs',t])
    links=read(E/'heaters.json')
    assert links['inputs']['bands.json']==digest(E/'bands.json')
    assert links['inputs']['jumpers.json']==digest(HERE/'jumpers.json')
    for group,v in read(HERE/'jumpers.json').items():
        run=local(group,v)
        k=run['key']
        rec=links['local'][k]
        ends=[s['socket']+' · 4, 5' for s in rec['points']]
        wires[k]=dict(group='heater',mm=round(rec['upper_mm'],2),od=5.,
              path=line(run),ends=ends,leads=2,bands=[],length_ok=False,
              bend=[round(rec[n],3)for n in ('bend_mm','need_mm')],
              near=rec['body'][1],gap=round(rec['body'][0],4))
        rows.append(run)
    for k,ends in [('filament1',['conv','V2 · 4, 5']),('filament3',['V1 · 4, 5','V3 · 4, 5'])]:
        wires[k]['ends']=ends
    assert len(rows)==154
    stats=b['paired'].copy()
    near=sorted(b['under5']+links['under5'],key=lambda u:u['lower_mm'])
    stats.update(near=len(near),tested=links['pair_comparisons'],mains=stats['mains']+links['extra_mains'])
    close=focus(rows,near+[stats['closest_mains'],stats['audio_worst']],b['full']['routes'])
    return dict(wires=wires,boxes=solids,close=close,summary=stats,
          points=places(cfg,p,t,rows),
          widest=b['largest_gap_mm'],bands=b['full']['bands'],size=p['size'],
          source=digest(E/'bands.json'),heater_source=digest(E/'heaters.json'))


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    d=display()
    s='window.loomScene='+json.dumps(d,separators=(',',':'),allow_nan=False)+';\n'
    dest=E/'loom.js'
    if sys.argv[1:]==['--save']:dest.write_text(s)
    assert dest.read_text()==s
    print(len(d['wires']),len(d['close']),len(d['boxes']),d['bands'])
