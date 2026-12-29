"""Evaluate stored quiet EL34 records. Do not acquire measurements or control equipment."""
import argparse
import json
from itertools import product
from math import isfinite
from pathlib import Path

VOLT=('bus_V','pin_V','cathode_V','plate_V','screen_V','feed_drop_V','shunt_V')
OHM=('return_ohm','stop_ohm','meter_ohm','shunt_ohm','screen_ohm')
ONE=(*VOLT,*OHM,'mask_uA','tube','socket_contact','source','meter','sink_basis')
LINES=(108,120,132,198,220,235.4,242)


def number(x):
    if type(x) not in (int,float) or not isfinite(x) or abs(x)>1.e14:raise ValueError('Invalid finite number')
    return float(x)


def exact(obj,keys):
    if type(obj)!=dict or set(obj)!=set(keys):raise ValueError('Missing or extra field')


def word(s):
    if not isinstance(s,str) or not s.strip() or s.strip().lower() in {'unknown','none','pending','n/a','?'}:
        raise ValueError('Missing evidence identifier')
    return s.strip()


def pair(v):
    if type(v)!=list or len(v)!=2:raise ValueError('Give lower and upper bounds')
    lo,hi=map(number,v)
    if lo>hi:raise ValueError('Reversed interval')
    return lo,hi


def current(b,p,r,s,m,mask):
    # Units are volts, ohms and µA. b and p include simultaneous acquisition
    # errors, common reference uncertainty and source motion during the record.
    # C23 or C24 injects through r. Direct pin current returns through r+s.
    eq=1.e6*((p-b)/(r+s)+p/m)
    possible=(eq+mask)*(1+s/r)
    return eq,possible


def interval(bus,pin,r,s,m,mask):
    rows=[current(*v,mask) for v in product(bus,pin,r,s,m)]
    net=[v for v,u in rows]
    top=max(u for _,u in rows)
    if top<0:raise ValueError('The readings contradict the given sink bound')
    return dict(net_pin_equivalent_uA=[min(net),max(net)],combined_positive_upper_uA=top)


def socket(data,bus):
    exact(data,ONE)
    for key in ('tube','socket_contact','source','meter','sink_basis'):word(data[key])
    vals={k:pair(data[k]) for k in VOLT+OHM}
    if vals['bus_V']!=bus:raise ValueError('Both legs need the same simultaneous bias record')
    if any(vals[k][0]<=0 for k in OHM):raise ValueError('Resistance must be positive')
    if max(vals['bus_V'][1],vals['pin_V'][1])>=0:raise ValueError('Grid data do not describe negative bias')
    if min(vals[k][0] for k in ('shunt_V','feed_drop_V','cathode_V'))<0:
        raise ValueError('Bound the current direction first')
    if vals['shunt_V'][1]>vals['cathode_V'][0]:raise ValueError('Resolve shunt and cathode references')
    if min(vals['plate_V'][0],vals['screen_V'][0])<=vals['cathode_V'][1]:
        raise ValueError('Invalid electrode reference')
    mask=number(data['mask_uA'])
    if mask<0:raise ValueError('Bound all opposing currents')
    pin=interval(bus,vals['pin_V'],vals['return_ohm'],vals['stop_ohm'],vals['meter_ohm'],mask)
    ik=[vals['shunt_V'][i]/vals['shunt_ohm'][1-i] for i in (0,1)]
    feed=vals['feed_drop_V'][1]/vals['screen_ohm'][0]
    # No subtraction of screen steering current. Assume nonnegative DC tube currents
    # and an intact common shunt for each socket. A coupling fault can invalidate this premise.
    pa=(vals['plate_V'][1]-vals['cathode_V'][0])*ik[1]
    ps=(vals['screen_V'][1]-vals['cathode_V'][0])*min(ik[1],feed)
    grid=[vals['pin_V'][i]-vals['cathode_V'][1-i] for i in (0,1)]
    return dict(**pin,grid_cathode_V=grid,cathode_A=ik,upper_plate_W=pa,upper_screen_W=ps,
                plate_comparison_reached=pa>=25.,screen_comparison_reached=ps>=8.)


def analyze(data):
    exact(data,('line_V','record','temperature_C','conditions','V5','V6'))
    if number(data['line_V']) not in LINES:raise ValueError('Identify the comparison line')
    number(data['temperature_C'])
    word(data['record'])
    for key in ('V5','V6'):
        exact(data[key],ONE)
    if word(data['V5']['socket_contact'])==word(data['V6']['socket_contact']):raise ValueError('Keep both contact records separate')
    if word(data['V5']['tube'])==word(data['V6']['tube']):raise ValueError('Use individual tube identifiers')
    c=data['conditions']
    exact(c,('simultaneous','quiet_DC','contact_verified','bounded_loading','steady_nonnegative_currents','independent_shunts'))
    if any(v is not True for v in c.values()):raise ValueError('Required DC assumptions are missing')
    bus=pair(data['V5']['bus_V'])
    y={key:socket(data[key],bus) for key in ('V5','V6')}
    return dict(line_V=data['line_V'],record=data['record'],sockets=y,release=False,
        hardware_verified=False,operation_authorized=False,
        scope='Conditional bounds at quiet DC with the stated independent intervals. No dynamic, hidden-path, tube identity, proof, full bias budget or physical acceptance follows.')


def collect(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError('Repeated field '+k)
        obj[k]=v
    return obj


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('json_record',type=Path)
    x=arg.parse_args()
    record=json.loads(x.json_record.read_text(encoding='utf-8-sig'),object_pairs_hook=collect)
    print(json.dumps(analyze(record),allow_nan=False,indent=2))


if __name__=='__main__':main()
