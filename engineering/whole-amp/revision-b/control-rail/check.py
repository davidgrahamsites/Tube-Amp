"""Assemble the offline, source-bound rail-loss comparison. Default checks the saved evidence."""
import json
import sys
from inputs import D,board,source,stamps,loads,read
from paths import screen,budget,wire
from pulses import active,high_rail
from analog import analog
from cut import closed

DEST=D/'evidence.json'


def collect():
    rows,values=loads()
    foil=screen()
    traces=active(rows)
    guard=closed()
    history=source()
    return dict(scope='T05-C, mathematical rail-loss screen only',hardware_verified=False,
        release=False,operation_authorized=False,order=False,source_hashes=stamps(),carrier=board(),
        supply=history,leads=wire(foil,history,guard['stop']['margin_at_supply_floor_mV']),
        current=values,paths=foil,pulses=traces,high=high_rail(values),budget=budget(foil,traces),
        isolated_when_stopped=guard,analog=analog())


def clean(data):
    if isinstance(data,dict):return {k:clean(v)for k,v in data.items()}
    if isinstance(data,list):return [clean(v)for v in data]
    if isinstance(data,float):return float(f'{data:.11g}')
    return data


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks require assertions.')
    result=clean(collect())
    if sys.argv[1:]==['--record']:
        DEST.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    elif len(sys.argv)>1:raise SystemExit('Expected no arguments or --record')
    assert result==read(DEST)
    print('check.py validated',len(result['source_hashes']),'project files, 14 native files and',
          len(result['pulses']),'PWM records. All operation and release holds retained.')
