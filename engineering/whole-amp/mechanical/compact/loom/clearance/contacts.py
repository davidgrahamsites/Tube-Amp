"""Bind the wire route to each installed contact and the intended socket sector."""
from routes import load,read,HERE
from surfaces import E,setup,inputs,valves
from sources import digest
from math import hypot
import json,sys

SOCKETS={
    'clean':{1:('CL_P1',1),2:('CL_IN',2),3:('CL_K1',3),4:('CL_P2',6),5:('CL_G2',7),6:('CL_K2',8)},
    'dirty':{1:('DR_P1',1),2:('DR_IN',2),3:('DR_K1',3),4:('DR_P2',6),5:('DR_G2',7),6:('DR_K2',8)},
    'follow':{1:('DR_P3',1),2:('DR_G3',2),3:('DR_K3',3),4:('B_PRE',6),6:('DR_CF',8)},
    'invert':{1:('PI_P1',1),2:('PI_G1',2),3:('PI_K',3),4:('PI_P2',6),5:('PI_G2',7)}}
JUMP={'V3':['DR_P3',1,7],'V4':['PI_K',3,8]}
FACES={'V1':['clean','filament3'],'V2':['dirty','filament1'],
       'V3':['follow','filament3'],'V4':['invert'],
       'V5':['outA','cathode5','gridA','g2A'],'V6':['outB','cathode6','gridB','g2B','lamp']}


def check_map(ledger):
    slots=ledger['slots']
    links=ledger['links']
    assert len(slots)==182 and len(links)==147
    joined={}
    for k,r in links.items():
        if not all(s['pins'] for s in r['sides']):continue
        a,b=r['sides']
        def label(u,pin):return u['port']+'.'+str(pin)
        pairs=[]
        for x,y in zip(a['pins'],b['pins'],strict=True):
            l,m=label(a,x),label(b,y)
            assert slots[l]['net']==slots[m]['net']!='EMPTY'
            pairs.append([l,m,slots[l]['net']])
        joined[k]=pairs
    assert len(joined)==8 and sum(map(len,joined.values()))==17
    assert ledger['branches']=={'J1101.1':['coil','rcoil'],'J1102.1':['mrail','rrail','t05drv'],
      'J1102.2':['mrail','rrail','t05drv'],'J1102.3':['mrail','rrail']}
    assert slots['J1001.5']['net']==slots['J1013.2']['net']=='CL_G2'
    assert slots['J1007.2']['net']==slots['J1003.4']['net']=='B_PRE'
    valves_map={}
    for i,(k,pinout) in enumerate(SOCKETS.items(),1):
        name=f'V{i}'
        port=links[k]['sides'][0]
        assert port['port']==f'J{1000+i}' and port['pins']==list(pinout)
        complete={}
        for index,(net,pin) in pinout.items():
            row=slots[port['port']+'.'+str(index)]
            assert row['net']==net
            assert row['destination'].startswith(f'{name} pin {pin}') or (
               name in JUMP and [net,pin]==JUMP[name][:2] and
               f'{name} pins {pin} and {JUMP[name][-1]}' in row['destination'])
            complete[pin]=net
        if name in JUMP:
            net,a,b=JUMP[name]
            assert complete[a]==net and b not in complete
            complete[b]=net
        assert set(complete)=={1,2,3,6,7,8}
        valves_map[name]=complete
    return joined,valves_map


def sectors(rows):
    axes=valves(setup()[1],inputs())['parts']
    items={v['key']:v for v in rows}
    entries={}
    for key,paths in FACES.items():
        body=axes[key]
        region=body['group']
        x,y,z=body['axis']
        locations=[]
        small=key not in ('V5','V6')
        cap=6.2 if small else 10.5
        for path in paths:
            item=items[path]
            ends=[s for s in item['sides'] if s['host']==region]
            assert len(ends)==1
            s,=ends
            a,b,c=s['point']
            assert s['axis']==2 and s['side']==1
            assert abs(c-(213.42 if small else 307.))<1e-5
            assert max(abs(a-x),abs(b-y))<=cap+.000001,(key,path,a-x,b-y)
            # Restrict the center to the socket area. No lug assignment or
            # clearance beyond the inspected terminal plane is inferred.
            radial=hypot(a-x,b-y)
            assert radial<(9.25 if small else 16.65)
            locations.append(dict(path=path,center=s['point'],offset_mm=radial,
                radius_limit_mm=9.25 if small else 16.65,
                extra_at_tip_mm=round(c-(z+body['socket_stack']),5)))
        entries[key]=locations
    return entries


def verify():
    from copy import deepcopy
    source=read(E/'branches.json')
    joined,small=check_map(source)
    cases=0
    for a in ('J1005.1','JM903.2','JR6.3','J1003.4','J1001.5','J1013.2','J1004.3'):
        change=deepcopy(source)
        change['slots'][a]['net']='WRONG'
        try:check_map(change)
        except AssertionError:cases+=1
        else:raise ValueError('Swapped pin accepted')
    rows=load()[-1]
    result=sectors(rows)
    changed=deepcopy(next(x for x in rows if x['key']=='clean'))
    changed['sides'][1]['point']=[132.04911755,32.3,213.42]
    try:sectors(rows+[changed])
    except AssertionError:cases+=1
    else:raise ValueError('Wrong socket accepted')
    assert cases==8 and len(result)==6
    return dict(sources={f.name:digest(f) for f in (E/'branches.json',HERE/'controls.json')},
         joined=joined,preamp=small,local_jumpers=JUMP,sectors=result,rejected=cases,
         members=sum(u['leads']for u in source['links'].values()),
         lug_clocking_verified=False,heater_links_complete=False,release=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    a=verify()
    s=json.dumps(a,indent=1,sort_keys=True,allow_nan=False)+'\n'
    f=E/'socket-sectors.json'
    if sys.argv[1:]==['--save']:f.write_text(s)
    assert s==f.read_text()
    print(a['members'],len(a['sectors']),a['rejected'],len(a['joined']))
