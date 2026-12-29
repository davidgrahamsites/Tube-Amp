"""Keep only the conductor table, low-voltage arithmetic and warm profile summaries in the reader."""
from pathlib import Path
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
import heater_wire as w
from heater_wire import E,read,sha

OUT=E/'heater-data.js'


def prepare():
    v=read(w.OUT)
    assert v==w.compute()
    r=read(w.PROFILES)['rows']
    q,=[x for x in r if x['path']==v['lowest']]
    assert q['line_V']==198
    edge=q['tests']['common']['limits']['allowed']['socket_V_min']
    c=edge['condition']
    assert abs(c['wire_ohm']-w.WIRE)<1.e-12
    b,s=c['ballast_ohm'],c['switch_ohm']
    low=dict(name=q['path'],volts=c['source_V'],load=w.h.equivalent(c['loads_ohm']),
             fixed=q['winding']['source_ohm']+b*s/(b+s),floor=w.h.LOW)
    voltage=low['volts']*low['load']/(low['load']+low['fixed']+w.WIRE)
    assert abs(voltage-edge['value'])<1.e-12
    cases=[]
    for row in sorted(r,key=lambda row:(row['line_V'],row['mode'],row['steps'])):
        key=row['path']
        state=v['possible_states'][key]
        bounds=v['limits_by_profile'][key]
        old=row['original'][-1]
        cases.append([key,row['line_V'],dict(waves='Clean',half='Half input',drive='Drive',quiet='Quiet',clean='Clean')[row['mode']],
                     row['steps'],old['direct_V'],old['raw_W'],state['inserted'],state['bypass'],
                     bounds['socket_low_V'],bounds['socket_high_V']])
    return dict(low=low,r20=w.R20,alpha=.00393,limit=w.WIRE*1000,amps=v['bound']['current_A'],
                profiles=cases,source=sha(w.OUT))


if __name__=='__main__':
    data=prepare()
    script='window.heaterData = '+json.dumps(data,allow_nan=False,separators=(',',':'))+';\n'
    if '--check'in sys.argv:assert script==OUT.read_text()
    else:OUT.write_text(script)
    print('heater_data.py',len(data['profiles']),'profiles')
