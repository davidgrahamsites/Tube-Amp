"""Bound heating of the fixed-tap series branch at a specified sine voltage."""
import itertools
import math
import json
from pathlib import Path
from hashlib import sha256

E=Path(__file__).resolve().parents[1]/'evidence'


def branch(v,w,r,c,l):
    current=v/math.hypot(r,w*l-1/(w*c))
    return (current,current**2*r,current/(w*c),math.sqrt(2.)*current/c*1e-6)


def limit(hz,v,r,c,l):
    w=math.tau*hz
    xlo=w*l[0]-1/(w*c[0])
    xhi=w*l[1]-1/(w*c[1])
    # The reactance interval is continuous. Its point closest to zero
    # maximizes the current for each resistance.
    closest=max(xlo,min(xhi,0.))
    hot=max(r[0],min(r[1],abs(closest)))
    amps=v/math.hypot(r[0],closest)
    watts=v**2*hot/(hot**2+closest**2)
    # Bound capacitor voltage and slope independently using the lowest C.
    vc=amps/(w*c[0])
    slope=math.sqrt(2.)*amps/c[0]*1.e-6
    result=(amps,watts,vc,slope)
    def grid(a):return tuple(a[0]+(a[1]-a[0])*i/10 for i in range(11))
    checks=[branch(v,w,*args) for args in itertools.product(*map(grid,(r,c,l)))]
    for a,b in zip(map(max,zip(*checks)),result):assert a<=b+1.e-10
    typical=branch(v,w,4.7,2.2e-6,18.e-9)
    fields=('current_Arms','series_W','capacitor_Vrms','slope_V_us')
    return dict(frequency_Hz=hz,hot_ohm=hot,reactance_ohm=[xlo,xhi],points=len(checks),
                limit=dict(zip(fields,result)),nominal=dict(zip(fields,typical)))


def run():
    source=E/'feedback-grid.json'
    model=json.loads(source.read_text())
    selected,=[g for g in model['grids'] if g['tag']=='damper']
    r,c,l=selected['input_intervals'][-3:]
    assert r==[4.465,4.935] and c==[1980,2420] and l==[0,1000]
    assert selected['passed']==selected['total']==1161216
    v=math.sqrt(25.*4.)
    rows=[limit(f,v,r,[q*1.e-9 for q in c],[q*1.e-9 for q in l]) for f in
          (20.,82.41,1000.,5000.,10000.,20000.,26928.2625697772,40000.,100000.)]
    examples=[]
    for t in (25,85,125):
        # Illustrative drift allowance only. Separate the wire allowance from the part.
        dt=abs(t-25.)*100.e-6
        lo=4.7*.99*(1.-dt)*.99
        hi=4.7*1.01*(1.+dt)*1.01
        assert lo>r[0] and hi<r[1]
        examples.append(dict(resistor_temperature_C=t,min_ohm=lo,max_ohm=hi,
              total_remaining_ohm=r[1]-hi,excess_with_01_ohm=hi+.1-r[1]))
    assert examples[-1]['excess_with_01_ohm']>0
    result=dict(reference_Vrms=v,release=False,hardware_verified=False,rows=rows,
       source={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),source)},
       resistor_examples=examples,all_frequencies_current_Arms=v/min(r),
       all_frequencies_series_W=v*v/min(r),free_air_voltage_25C_Vrms=math.sqrt(3.5*min(r)),
       scope='Specified voltage across the damper. A sine stress calculation independent of source capability. Use 1% initial tolerance, 100 ppm per degree Celsius and a further 1% example resistance change. Limits apply to the complete branch including its leads. No permission to drive a high-frequency load.')
    (E/'damper-bounds.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print('checked',len(rows),sum(t['points'] for t in rows),result['all_frequencies_series_W'])


if __name__=='__main__':run()
