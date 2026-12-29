"""Reconcile the 12.6 V feed, reference tails and heater socket jumpers."""
from routes import read
from surfaces import E

PATCH={'V12':('V1','V2'),'V34':('V3','V4')}
FLOW=(('filament1','conv','V2'),('heater12','V2','V1'),
      ('filament3','V1','V3'),('heater34','V3','V4'))


def map_contacts(branches,ends):
    assert branches['links']['heaterRef']['leads']==2
    assert branches['links']['heaterRef']['sides'][0]['port']=='J1108'
    for k,net in (('1','PRE_HEAT_A'),('2','PRE_HEAT_B')):
        slot=branches['slots']['J1108.'+k]
        assert slot['net']==net and slot['paths']==['heaterRef']
    seen={}
    for v,terminals in ends.items():
        if v not in ('V1','V2','V3','V4'):continue
        for s in terminals:
            if s['path'].startswith('filament'):
                seen.setdefault(s['path'],set()).add(v)
    assert seen==dict(filament1={'V2'},filament3={'V1','V3'})
    for name in ('filament1','filament3'):
        f=branches['links'][name]
        assert f['group']=='heater' and f['leads']==2 and f['outside_mm']==5.
    return {f'V{i}':{'4':'PRE_HEAT_A','5':'PRE_HEAT_B','9':'OPEN'} for i in range(1,5)}


def continuity(records,flow):
    assert len(flow)==4 and len(records)==4
    assert tuple(flow)==FLOW
    node='conv'
    valves=set()
    for label,src,dst in flow:
        assert src==node and dst not in valves
        assert records[dst]=={'4':'PRE_HEAT_A','5':'PRE_HEAT_B','9':'OPEN'}
        valves.add(dst)
        node=dst
    assert valves=={'V1','V2','V3','V4'}


def check():
    from copy import deepcopy
    b=read(E/'branches.json')
    sectors=read(E/'socket-sectors.json')['sectors']
    choices=map_contacts(b,sectors)
    continuity(choices,FLOW)
    misses=0
    for name in choices:
        crossed=deepcopy(choices)
        crossed[name]['4'],crossed[name]['5']=crossed[name]['5'],crossed[name]['4']
        try:continuity(crossed,FLOW)
        except AssertionError:misses+=1
        else:raise ValueError(name)
        for pin,net in (('4','PRE_HEAT_B'),('5','PRE_HEAT_A'),('9','GND'),('4','HEAT6_A'),('5','HEAT6_B')):
            bad=deepcopy(choices)
            bad[name][pin]=net
            try:continuity(bad,FLOW)
            except AssertionError:misses+=1
            else:raise ValueError(name)
    for k in range(4):
        try:continuity(choices,FLOW[:k]+FLOW[k+1:])
        except AssertionError:misses+=1
        else:raise ValueError(k)
    assert misses==28
    return dict(contacts=choices,open_pins=4,tested=misses,flow=FLOW,
        reference=['J1108.1','J1108.2'],supplies_separate_in_map=True,measured=False)

def loss(lengths):
    # Compare the copper in each section, one way per conductor. Put the
    # reference divider at the converter. It draws no current in these links.
    # At low voltage, cold start and under fault the currents can differ.
    data={}
    forward=0.
    power=0.
    for n,(k,src,dst) in enumerate(FLOW):
        leg=(lengths[k]*1.12+60.)/1000.
        current=.150*(4-n)
        resistance=leg*2*.0232*1.30
        forward+=current*resistance
        power+=current**2*resistance
        data[k]=dict(from_node=src,to_node=dst,centerline_mm=lengths[k],leg_m=leg,
                current_A=current,hot_ohm=resistance,drop_V=current*resistance,
                terminal_V=12.6-forward)
    assert len(data)==4
    check=sum(data[k]['hot_ohm']*data[k]['current_A'] for k in data)
    assert abs(12.6-check-data['heater34']['terminal_V'])<1.e-9
    return dict(segments=data,heater_A=.6,drop_mV=forward*1000.,lost_mW=1000.*power,
               input_V=12.6,separate_reference_mA=12.6/400.*1000.,
               reach_V=12.6-forward,under_load_measured=False,contact_loss_included=False)
