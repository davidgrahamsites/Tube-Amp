"""Predict ground-borne disturbance from signed center-tap current statistics."""
from pathlib import Path
import hashlib,json,math,sys
HERE=Path(__file__).resolve().parent
LAYOUT=HERE.parent
E=HERE/'evidence'
ROUTES=['film','mated','direct']
LOAD=LAYOUT/'installed-view/evidence/mated-loads.json'
OUT=E/'transfer.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def currents():
    bank=read(LOAD)
    named={sha(p):p for p in (LAYOUT/'evidence').glob('loss-*.json')}
    src={}
    for digest in sorted(set(bank['inputs'].values())):
        f=named[digest]
        d=read(f)
        w=d['windows'][-1]
        c=w['cards']
        assert w['span_s']==.1 and not d['release'] and not d['hardware_verified']
        for name,value in {'R38':'22k','Rtrim':'21000','R503':'33k','Rhold':'2.09e+06','R110':'1.0','R111':'1.0',
                           'C27':'10u','Rbranch':'100k','Dhold':'DI_BAV199','Rctsense':'.1'}.items():
            assert c[name]['value']==value
        a=c['Rctsense']
        tags=sorted(tag for tag,s in bank['inputs'].items() if s==digest)
        for tag in tags:
            x=bank['records']['power']['GND']['cases'][tag]
            assert math.isclose(x['A'],a['rms_A'],abs_tol=1e-12)
            assert x['flow']['anchor']=='J1107.1' and list(x['flow']['sinks_A'])==['C29.2']
        assert a['nodes']==['htct','0']
        src[f.name]=dict(sha256=digest,fixture=d['fixture'],loads=tags,
            center_A={key:a[key] for key in ('mean_A','rms_A','peak_A')},
            C29_A_rms=c['C29']['rms_A'],R4_V_mean=c['R4']['mean_V'])
    assert len(src)==19 and sum(len(o['loads']) for o in src.values())==24
    return src
def calculate(source,mesh):
    # In the pulse band, freeze the C27 voltage relative to the local R440 pad.
    # Compare the zero incremental diode resistance and open diode endpoints.
    # Hold the storage capacitor's small signal voltage fixed; omit valve grid loading.
    transfer=(1/54000)/(1/54000+1/22000+1/2.09e6+1/1e5)
    limiting=22000/(54000+22000)
    assert 0<transfer<limiting<1
    cases=[]
    for name,s in source.items():
        a=s['center_A']
        peak=a['peak_A']
        rms=a['rms_A']
        ac=math.sqrt(rms**2-a['mean_A']**2)
        z=mesh['relative_to_C29_mohm']
        diff=z['R503.2']-z['R440.2']
        assert math.isclose(diff,mesh['transfer_mohm'],abs_tol=1e-12)
        def response(t):
            return dict(peak_uV=abs(t)*1000*peak,rms_uV=abs(t)*1000*rms,ac_rms_uV=abs(t)*1000*ac,
                        signed_mean_uV=t*1000*a['mean_A'])
        # Incremental JP027.2 relative to either cathode if its own limiter and shunt drop stay fixed.
        # Cathode connection locations are alternatives, never a recommendation to join shunts.
        def pulse(t):
            return dict(ac_rms_uV=abs(t)*1000*ac,conditional_peak_uV=abs(t)*1000*peak)
        tests={k:{state:pulse(z['R440.2']+factor*diff-z[k]) for state,factor in (
            ('diode_off',0),('diode_on',transfer),('unloaded_divider',limiting))}
                for k in ('R440.2','C29.2','J1107.1')}
        cases.append(dict(current=name,pads=response(diff),bias_to_fixed_cathode_drop=tests))
    return dict(plane=mesh['layout'],grid_mm=mesh['grid_mm'],transfer_uohm=mesh['transfer_mohm']*1000,
        injection_divider=transfer,unloaded_divider=limiting,rows=cases)
def main():
    src=currents()
    worst=max(src,key=lambda k:src[k]['center_A']['peak_A'])
    assert worst=='loss-drive-132-64.json' and worst==max(src,key=lambda k:src[k]['center_A']['rms_A'])
    hashes={p.name:sha(p) for p in (LOAD,HERE/'solve_plane.py',Path(__file__))}
    allrows=[]
    for grid in (150,100):
        for tag in ROUTES:
            p=E/f'{tag}-{grid}.json'
            if not p.exists() and '--preview' in sys.argv:continue
            m=read(p)
            assert m['layout']==tag and m['grid_mm']==grid/1000
            assert m['script']==hashes['solve_plane.py'] and m['residual']<1e-6 and m['energy_error']<1e-6
            assert m['board']==sha(LAYOUT/(tag+'-review')/'power/PowerControl_B.kicad_pcb')
            assert m['adapter']==sha(LAYOUT/'current/adapter.py') and m['plane']==sha(LAYOUT/'current/plane.py')
            hashes[p.name]=sha(p)
            r=calculate(src,m)
            allrows.append(r)
            w=next(x for x in r['rows'] if x['current']==worst)
            print(tag,grid,round(r['transfer_uohm'],4),w['pads'],{k:round(x['diode_on']['conditional_peak_uV'],4) for k,x in w['bias_to_fixed_cathode_drop'].items()})
    if '--preview' in sys.argv:return
    changes={}
    for i,tag in enumerate(ROUTES):
        a,b=[allrows[i+j]['transfer_uohm'] for j in (0,3)]
        changes[tag]=100*(b/a-1)
    d=dict(hashes=hashes,source=src,grid_change_percent=changes,worst=worst,ports=['J1107.1','C29.2','R503.2','R440.2'],
        scope='80 C DC copper only. Rctsense is total center-tap return. The two remote 1 ohm shunts and cabling are unplaced. Fixed local C27 and store references. No inductance, loop pickup or speaker model.',
        release=False,hardware_verified=False,meshes=allrows)
    print(changes)
    s=json.dumps(d,indent=1,allow_nan=False)+'\n'
    if '--check' in sys.argv:assert OUT.read_text()==s
    else:OUT.write_text(s)
if __name__=='__main__':
    assert __debug__
    main()
