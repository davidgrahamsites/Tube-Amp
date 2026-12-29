"""Change only the DC resistance of L1 at each line setting."""
from simulate import sys, run, LINES, E, json

if __name__ == '__main__':
    assert __debug__
    v = int(sys.argv[1])
    ohm = 135 - LINES[v]
    record = run(v, resistance=ohm)
    path = E / f'winding-{v}-{ohm}.json'
    data = json.dumps(record,indent=1,allow_nan=False)+'\n'
    if sys.argv[2:]==['--save']:
        path.write_text(data)
    assert path.read_text()==data
    print(v,ohm,record['result']['max_signal_V'])
