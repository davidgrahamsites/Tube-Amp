"""Run a +2% secondary sensitivity and a separate rearm trial against the same line."""
import json
from board import E,check
from supply import build, m
from solve import solve
from metrics import measure


def stress(v, rearm):
    d,hz=build(v)
    # Use the B1 working-voltage sensitivity on the HV windings, including the tapped leg.
    for label in 'Et Ft Ea Fa Eb Fb'.split():
        card,=[s for s in d.splitlines() if s.startswith(label+' ')]
        left,turns=card.rsplit(' ',1)
        d=m.replace_card(d,label,left+' '+str(float(turns)*1.02))
    if rearm:
        # Hypothetical line close with a separate, still healthy precharge reset.
        for label in ('Vstage','Vallow','Vgate'):
            card,=[s for s in d.splitlines() if s.startswith(label+' ')]
            prefix=card.split(' 10.3 ')[0].rstrip(')')
            d=m.replace_card(d,label,prefix+' 9.4 1 9.4001 0)')
        d=d.replace('I=10.44343125*','I=10.44343125*V(gate)*')
        assert '10.44343125*V(gate)' in d
    return d,hz


if __name__=='__main__':
    check()
    for rearm in (False,True):
        print('Starting winding +2%, rearm',rearm,flush=True)
        row,t,y=solve(132,.0001,stress(132,rearm),stop=9.7)
        measure(row,t,y)
        if not rearm:
            row.pop('rearm_ohm_J',None)
        row.update(hv_turns_factor=1.02,reset_trial=rearm)
        print(row['full'],row['return_cycle'],flush=True)
        p=E/('rearm.json' if rearm else 'turns.json')
        p.write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
