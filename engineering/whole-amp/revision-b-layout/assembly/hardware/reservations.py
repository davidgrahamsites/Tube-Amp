"""Compare the existing case reservations with the new loose studies, without granting fit credit."""
from schedule import DATA,PRESENT,DRAW,BASE
from pathlib import Path
from hashlib import sha256
import json,sys
def digest(f):return sha256(f.read_bytes()).hexdigest()
def allowance(u,v):
    return [round(a-b,4)for a,b in zip(u,v)]
def solve():
    source,receipt,layout=DATA/'chassis.json',DRAW/'receipts.json',PRESENT/'layout.json'
    bodies=json.loads(source.read_bytes())['parts']
    docs=json.loads(receipt.read_bytes())
    current=json.loads(layout.read_bytes())
    def size(k):
        b=current['assemblies'][k]['bounds']
        return allowance(b[3:],b[:3])
    room=size('FX')
    assert room==bodies['FX']['nominal']==[80,63,68]
    for k in ['fxcatalog','fxprimary','fxsecondary']:
        doc=docs[k]
        assert digest(BASE.parents[3]/doc['file'])==doc['sha256']
    m=bodies['MATR0206'];c=bodies['CONV']
    assert m['display_only'] and not m['frame_holes']and m['tab_check']['verified']==8
    assert c['pin_check']['verified']==5 and c['pin_check']['absent']==6
    assert c['size']==[40.6,25.4,15.8] and c['nominal']==[40.6,25.4,10.2]
    assert c['upper']==[41.1,25.9,16.8]
    # Treat the bracket projection as an unknown, fully independent of the EI plate.
    # S is the core stack. Both foot extensions contribute to depth.
    stack=m['core_reference_mm'][1]
    rows=[dict(projection_mm=v,depth_mm=stack+2*v,remaining_mm=room[1]-stack-2*v)for v in [12,13.5,14,15,16]]
    total=allowance(room,m['size'])
    assert total==[3.8,1,1.4]and rows[1]['depth_mm']==m['size'][1]
    converter=size('conv')
    assert converter==[54,38,25]
    # Two independent ±0.5 mm values. Do not assign an input-output connection.
    trial=dict(available=converter,body=c['nominal'],full=c['size'],upper=c['upper'],
               remaining=allowance(converter,c['upper']),geometric_check=c['pin_check'],
               pin_diameter_tolerance=.1,pin_pitch_tolerance=.25,body_tolerance=.5)
    assert trial['remaining']==[12.9,12.1,8.2]
    return dict(unit='mm',frame=current['frame'],transformer=dict(available=room,visual=m['size'],
              remaining=total,assumptions=rows,projection_limit=(room[1]-stack)/2,source=docs['fxmodel']['url']),
              converter=trial,inputs={f.name:digest(f)for f in [source,receipt,layout]},
              note='Compare total spans in the trial orientation. Exclude extra support, placement, thermal clearance, terminals outside the models and wires. Preserve the cabinet check with its own installation allowances. This does not measure either item.',
              physical=False,fabrication=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    data=solve()
    s=json.dumps(data,sort_keys=True,indent=1,ensure_ascii=False)+'\n'
    p=DATA/'loose_cases.json'
    if '--save'in sys.argv:p.write_text(s)
    assert p.read_text()==s
    print('Total remaining mm',data['transformer']['remaining'],data['converter']['remaining'])
