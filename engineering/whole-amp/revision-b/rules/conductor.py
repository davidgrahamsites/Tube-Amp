"""Rebuild the conductor and return ledger from the verified input snapshots."""
import csv
import json
from duty import LOADS,duty
from loading import Read,collect,hot_feed
from geometry import HERE,E,sha
from metal import target,examples
import tap


def ring_checks(data):
    # Do not use this simple radial calculation on slots or offset drills.
    rings=[]
    for item in data['parts']:
        for p in data['packages'].get(item['package'],[]):
            dx,dy=p['hole_mm']
            if not dx or not p['number']:
                continue
            w,h=p['bounds_mm']
            simple=abs(dx-dy)<1e-8
            rings.append(dict(ref=item['ref'],contact=p['number'],hole_mm=dx,
               ring_mm=round((min(w,h)-dx)/2,6) if simple else None))
    return dict(plated_holes=len(rings),minimum_mm=min(r['ring_mm'] for r in rings if r['ring_mm'] is not None),
        under_0254=[r for r in rings if r['ring_mm'] is None or r['ring_mm']<.254])


def compare(read):
    q=read('insulation')
    roles=[]
    annular={}
    for name,b in q['boards'].items():
        model=read(name+'-packages')
        assert q['sources'][name+'-packages.json']==read.inputs[name+'-packages.json']
        annular[name]=ring_checks(model)
        for n,data in b['named'].items():
            label=duty(name,n,data['path'])
            i,r,length,old,info=LOADS[label]
            record=dict(drawing=name,net=n,level=data['level'],duty=label,
                positions=' '.join(data['pins']),assumed_A=i,allowed_mohm=r,
                example_mm=length,drawing_floor_mm=max(data['inherited_width_mm'],old),
                length_verified=False,hardware_verified=False,release=False,checks=info)
            roles.append(record)
    assert len(roles)==259
    return roles,annular


def branches():
    trials={}
    for label,(i,r,length,w,notes) in LOADS.items():
        if i is None:
            continue
        trials[label]=dict(assumed_rms_A=i,max_mohm=r,trial_mm=length,scope=notes,
            cases=[dict(um=um,via_count=count,**target(i,r,length,um,w,count))
                   for um in [30,60] for count in [0,2]])
    return trials


def pulse(i2t,amp):
    return [dict(mohm=r,drop_V=amp*.001*r,energy_J=i2t*.001*r)
        for r in (.25,1.3,2.9,5,10)]


def write():
    read=Read()
    roles,annular=compare(read)
    s=collect(read)
    hot=hot_feed(read('bank-screen'))
    result=dict(hardware_verified=False,pcb_authorized=False,release=False,
       scope='Separate planning limits from modeled steady current and fault pulses. No lengths or temperatures verified. All power paths remain on hold.',
       annular=annular,prototypes=branches(),examples=examples(),observations=s,regulators=hot,
       fixed_tap=tap.check(read),
       earlier_charge_screen=pulse(s['wire_charge_I2t_A2s'],s['wire_charge_max_A']),
       source_sha256=read.inputs,
       scripts={f.name:sha(f) for f in sorted(HERE.glob('*.py')) if f.stem in
                ('loading','metal','tap','duty','conductor')})
    path=E/'conductor-ledger.csv'
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(roles[0]))
        writer.writeheader()
        writer.writerows(roles)
    result['ledger_sha256']=sha(path)
    (E/'conductor.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(len(roles),'nets',sum(bool(r['assumed_A']) for r in roles),'with trial current')
    print([(k,v['plated_holes'],v['minimum_mm'],len(v['under_0254'])) for k,v in annular.items()])
    print('Low regulator inputs for 25 milliohms more',hot['added'][1])


if __name__=='__main__':write()
