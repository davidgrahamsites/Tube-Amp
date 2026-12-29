"""Retain the failed controls and challenge the slowest drop-out paths."""
from cases_guard import run,jobs,g,json
def more():
    for t in (.125,1.,1.9,2.8,3.75):
        yield 'phase',dict(law=1,event='guard',initial=267,bleed_open=True,ms=.6,short_ch=True,phase_us=t,logic_us=8.055,extra=True)
    for n in (120,160):
        yield 'late_guard',dict(law=1,event='guard',initial=267,bleed_open=True,ms=.6,short_ch=True,supervisor_us=n)
    for e in ('raw_arm','edge_arm'):
        yield 'rearm',dict(law=1,event=e,ms=2.)
    for e in ('boot','boot_absent'):
        yield 'initial',dict(law='fet',event=e,ms=1.4,oc=True,limit=2.)
    for law in ('fet',1,3):
        yield 'low_current',dict(law=law,event='rise',initial=0,bus=320,oc=True,limit=2.18,logic_us=8.055,ms=.6)
    for law in ('fet',1):
        yield 'missing_current',dict(law=law,initial=0,ms=.7)
    for law in ('fet',1):
        yield 'fastest',dict(law=law,initial=285.424,cap_u=45,corner=31,od=.020,logic_us=8.055,bleed_open=True,short_ch=True,extra=True)
if __name__=='__main__':
    p=list(jobs())[44][1]
    assert p['event']=='transient_loss' and 'Vblock block 0 PWL' in g.build(p)
    rows=json.loads((g.E/'runs-0.json').read_text())
    # Replace the single preflight row that omitted the intended three-microsecond gap.
    assert rows[22]['index']==44
    rows[22]=dict(index=44,group='challenge',**run(p))
    (g.E/'runs-0.json').write_text(json.dumps(rows,allow_nan=False,indent=1)+'\n')
    out=[]
    for tag,p in more():
        r=run(p)
        print(tag,r['fault_to_off_us'],round(r['gate_end_V'],4),r['switch_peak_W'],flush=True)
        out.append(dict(group=tag,**r))
    (g.E/'more.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
