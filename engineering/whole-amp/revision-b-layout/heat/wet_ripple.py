"""Use the verified wet-cell bias and output port to resolve the two small capacitors."""
from pathlib import Path
from unittest.mock import patch
import numpy as np
from wet_cell import seed,E,read
from positions import geometry
import sys
import wet_cross as cross


def responses(point,short=False,command=False,freeze=False):
    trim,level=point['trim_total_ohm'],point['command_V']
    # Keep the first columns of both independent port excitations.
    ac=seed.cal.base.ac
    saved=[]
    def capture(deck,outputs,nodes):
        assert 'CF io out 10p' in deck and 'CBI bo be 1n' in deck
        assert 'RLOAD out 0 110k' in deck
        if short:deck=deck.replace('RLOAD out 0 110k','RLOAD out 0 10000.1')
        v,dc=ac(cross.condition(deck,point,command,freeze),(*outputs,'v(io)','v(bo)','v(be)'),nodes)
        saved.append(v)
        return v[:,:2],dc
    seed.calibrated.cache_clear()
    with patch.object(seed.cal.base,'ac',capture):
        matrix,dc=seed.calibrated(trim,level)
    assert len(saved)==2 and abs(dc['be']-level)<.002
    return np.stack(saved,axis=-1)


def currents(v,f):
    parts={}
    for ref,y,c in [('C630',v[:,2]-v[:,1],1.e-11),('C631',v[:,3]-v[:,4],1.e-9)]:
        i=np.abs(2*np.pi*f*y*c)
        assert np.isfinite(i).all()
        m=int(i.argmax())
        parts[ref]=dict(f_Hz=float(f[m]),rms_A=float(i[m]),max_V=float(abs(y).max()),
                 cap_F=c,series_ohm=.1,W=float(i[m]**2*.1),at_1k_A=float(i[49]))
    return parts


def run(folder):
    for k,pads in [('C630',{'OTA_IO','WET_BUF'}),('C631',{'BIAS_DRIVE','BIAS_E'})]:
        assert {p[1] for p in geometry('reverb')[k]['pads']}==pads
    src=E/'loss-wet.json'
    x=read(src)
    f=seed.cal.FREQ
    seed.cal.base.FREQ=f
    assert np.array_equal(f,np.arange(20,20020,20))
    rows=[]
    for point in x['rows']:
        level=point['command_V']
        cases=[(False,False),(True,False)]
        if level==cross.LEVEL:cases.append((False,True))
        for command,freeze in cases:
            data=[responses(point,short,command,freeze) for short in (False,True)]
            rec=cross.record(data,point,command,freeze)
            rows.append(rec)
            rec['branches']=[]
            for label,raw in zip(('open','closed'),data,strict=True):
                v=raw[:,:,0]
                rec['branches'].append(dict(first_shunt=label,peak_output_rms_V=float(abs(v[:,1]).max()),
                       parts=currents(v,f)))
            print('wet_ripple.py',level,command,freeze,rec['delta_gain'],rec['port_error_V'],
                  [q['rms_A'] for q in rec['branches'][0]['parts'].values()],flush=True)
    assert len(rows)==15
    cross.publish(folder,rows,src,__file__)


if __name__=='__main__':run(Path(sys.argv[1]))
