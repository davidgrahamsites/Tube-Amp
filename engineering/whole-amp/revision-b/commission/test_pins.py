"""Exercise two-node leakage bounds against synthetic readings. Leave the saved bench evidence blank."""
from pathlib import Path
from itertools import product
from copy import deepcopy
from hashlib import sha256
import json
import sys
import pins

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
FILM=R.parents[1]/'component-selection/evidence/KYET-KP223J2J1001.txt'


def reading(v,i,j,mask,r,s,m):
    return (v+1.e-6*(i*r+(j-mask)*(r+s)))/(1+(r+s)/m)


def example():
    def side(label,f,g):
        b=-38.
        v=reading(b,f,g,0.,220000.,1500.,250.e6)
        return dict(tube='SYNTHETIC-'+label,socket_contact='example contact '+label,
          source='generated DC control',meter='simulated 250 Mohm input',sink_basis='assumed for test only',
          bus_V=[-38.05,-37.95],pin_V=[v-.05,v+.05],cathode_V=[.68,.71],plate_V=[420.,422.],
          screen_V=[360.,364.],feed_drop_V=[6.2,6.6],shunt_V=[.029,.031],return_ohm=[217800.,222200.],
          stop_ohm=[1485.,1515.],meter_ohm=[247.5e6,252.5e6],shunt_ohm=[.99,1.01],
          screen_ohm=[1726.,1874.],mask_uA=.1)
    return dict(line_V=220,record='SYNTHETIC ONLY · no hardware',temperature_C=25.,
       conditions=dict(simultaneous=True,quiet_DC=True,contact_verified=True,bounded_loading=True,
            steady_nonnegative_currents=True,independent_shunts=True),
       V5=side('V5',.1,.9),V6=side('V6',1.,3.))


def bound():
    checks=0
    worst=0.
    for r,s,m,b,i,j,h in product([217800.,220000.,222200.],[1485.,1500.,1515.],[1.e7,2.5e8,1.e9],
                                  [-45.,-38.,-30.],[0.,.01,2.,10.],[0.,1.,5.,20.],[0.,.1,1.]):
        p=reading(b,i,j,h,r,s,m)
        net,top=pins.current(b,p,r,s,m,h)
        assert abs(net-(i*r/(r+s)+j-h))<1.e-8 and top+1.e-8>=i+j
        for dp,db in product([-.05,.05],repeat=2):
            x=pins.interval([b+db-.05,b+db+.05],[p+dp-.05,p+dp+.05],
                [217800.,222200.],[1485.,1515.],[m*.99,m*1.01],h+.001)
            lo,hi=x['net_pin_equivalent_uA']
            assert lo-1.e-8<=net<=hi+1.e-8 and x['combined_positive_upper_uA']+1.e-8>=i+j
            checks+=1
            worst=max(worst,x['combined_positive_upper_uA']-i-j)
    return checks,worst


def reject():
    errors=0
    trials=[('V5','meter_ohm',[0,1]),('V6','pin_V',[-32.,-33.]),('V5','meter_ohm',[None,1]),
        ('V6','mask_uA',-1.),('V5','pin_V',[-50.,-49.]),('V6','pin_V',[0.,1.]),('V5','bus_V',[-10.,-9.]),
        ('V6','return_ohm',[True,3]),('V6','shunt_V',[-1.,.12]),('V5','cathode_V',[0.,.8]),
        ('V5','plate_V',[0.,100.]),('V6','shunt_V',[float('nan'),.1]),('V6','mask_uA',float('inf')),
        ('V5','stop_ohm',[1e-4,-1]),('V6','source',''),('V5','meter','unknown'),('V6','sink_basis','?'),
        ('V6','tube','SYNTHETIC-V5'),('V6','socket_contact','example contact V5'),
        ('V5','extra','field'),(None,'line_V',221),(None,'temperature_C','35C'),(None,'record',False)]
    trials+=[('conditions',k,False) for k in example()['conditions']]
    for label,key,x in trials:
        sample=example()
        obj=sample[label] if label else sample
        obj[key]=x
        try:pins.analyze(sample)
        except ValueError:errors+=1
        else:raise AssertionError((label,key,x))
    for k in pins.ONE:
        sample=example()
        del sample['V6'][k]
        try:pins.analyze(sample)
        except ValueError:errors+=1
        else:raise AssertionError(k)
    try:json.loads('{"x":0,"x":0}',object_pairs_hook=pins.collect)
    except ValueError:errors+=1
    else:raise AssertionError()
    return errors


def verify():
    q=example()
    a=pins.analyze(q)
    assert not a['operation_authorized'] and a['sockets']['V5']['combined_positive_upper_uA']<2.
    assert a['sockets']['V6']['combined_positive_upper_uA']>4.
    bad=deepcopy(q)
    bad['V6']['shunt_V']=[.1,.15]
    bad['V6']['feed_drop_V']=[46,47]
    stress=pins.analyze(bad)['sockets']['V6']
    assert stress['plate_comparison_reached'] and stress['screen_comparison_reached']
    text=' '.join(FILM.read_text().split())
    assert all(v in text for v in ('KP223J2J1001','10,000 Mohm','Vt=100 VDC','60±5 sec.'))
    raw=(E/'one-uses.csv').read_text(encoding='utf-8-sig').splitlines()
    assert all(any(k in x and 'KP223J2J1001' in x and 'Main' in x for x in raw) for k in ['C23','C24'])
    checks,worst=bound()
    assert checks==15552
    keys=(Path(__file__),Path(pins.__file__),FILM,E/'one-uses.csv')
    return dict(synthetic=True,physical_records=0,release=False,checks=checks,negative_controls=reject(),
          maximum_looseness_uA=worst,test_V=100,test_s=[55,65],IR_min_ohm=1e10,test_nA=100/1e10*1.e9,
          example=a,overload=stress,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in keys})


if __name__=='__main__':
    assert sys.argv[1:] in (['--check'],['--write'])
    result=verify()
    for name,q in [('idle-synthetic.json',example()),('idle-tests.json',result)]:
        p=E/name
        raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[1]=='--write':p.write_text(raw)
        assert p.read_text()==raw
    print(result['checks'],result['negative_controls'],result['example']['sockets'])
