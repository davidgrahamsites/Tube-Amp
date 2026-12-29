"""Check a separate first-edge memory. Reuse only identical downstream pilot decks."""
from dataclasses import dataclass, asdict
from itertools import product
from hashlib import sha256
from pathlib import Path
import json
import pilot_replay as fixture
from pilot_replay import E,old
from u4_command import change


@dataclass(frozen=True)
class State:
    arm: bool=False
    consumed: bool=False
    enable: bool=False


def update(s,arm,clear,cold=False):
    # The two preset inputs are permanently high. Each data input is also high.
    # The first clock is ARM. The second clock is the first Q output.
    if cold and not clear:raise ValueError("Cold reset must also inhibit the output.")
    first=(s.consumed or (arm and not s.arm)) and not cold
    edge=first and not s.consumed
    q=(s.enable or edge) and not clear
    return State(arm,first,q),edge


def state_graph():
    # Start in reset. Include a held-high request. Test either ordering of close events.
    seen=set()
    todo=[State(False),State(True)]
    arcs=[]
    while todo:
        s=todo.pop()
        if s in seen:continue
        seen.add(s)
        for arm,clear in product((False,True),repeat=2):
            y,rising=update(s,arm,clear)
            if s.consumed:
                assert y.consumed and not rising
                if not s.enable:assert not y.enable
            if clear:assert not y.enable
            if y.enable and not s.enable:assert rising and arm and not s.arm
            arcs.append(dict(initial=asdict(s),arm=arm,clear=clear,next=asdict(y),rising=rising))
            if y not in seen:todo.append(y)
    assert len(seen)==6 and len(arcs)==24
    return arcs


def scenario(sequence):
    state=State()
    events=[]
    for label,arm,clear,cold in sequence:
        state,sent=update(state,arm,clear,cold)
        events.append(dict(label=label,second_clock=sent,**asdict(state)))
    return events


def adverse():
    first=[('initial reset',False,True,True),('ready',False,False,False),
           ('valid request',True,False,False),('release',False,False,False),
           ('pilot lost',False,True,False),('pilot restored',False,False,False)]
    safe=scenario(first+[('false request',True,False,False)])
    wrong=scenario(first+[('reset used state',False,True,True),
                         ('unqualified second request',True,False,False)])
    early=scenario([('cold',False,True,True),('bad initial request',True,False,False)])
    held=scenario([('key held at reset',True,True,True),('reset released',True,False,False)])
    assert not safe[-1]['enable'] and wrong[-1]['enable'] and early[-1]['enable'] and not held[-1]['enable']
    return dict(correct=safe,invalid_reset=wrong,false_first_edge=early,held_at_power=held)


def filter_edges(deck,events):
    # An event in this fixture stands for a qualified edge, not an unfiltered switch level.
    state=State()
    passed=[]
    for t in events:
        state,rising=update(state,True,False)
        if rising:passed.append(t)
        state,_=update(state,False,False)
    assert len(passed)==1
    a,=[row for row in deck.splitlines() if row.startswith('Vclock edge ')]
    cmd='Vclock edge 0 PWL(0 0'
    mark=passed[0]
    cmd+=f' {mark:.8f} 0 {mark+.0000001:.8f} 1 {mark+.0000021:.8f} 1 {mark+.0000022:.8f} 0)'
    return change(deck,a,cmd),passed


def compare():
    _,sel,cap=old.inputs()
    raw=json.loads((E/'u4-inhibit.json').read_text())['rows']
    start={q['rail']:q for q in raw if q['index']==0}
    evidence=json.loads((E/'pilot-replay.json').read_text())['rows']
    by={(q['raw_V'],q['mode']):q for q in evidence}
    records=[]
    for v,case in product((16.,27.),('false_clock','late_clock')):
        src,meta=fixture.build(v,case,start[v],sel,cap)
        old_trial=by[v,case]
        gap=by[v,'gap']
        assert meta['applied']==old_trial['applied'] and len(meta['edges_s'])==2
        dest,sent=filter_edges(src,meta['edges_s'])
        assert old.trace.stamp(dest)==gap['applied']
        assert dest==fixture.build(v,'gap',start[v],sel,cap)[0]
        assert abs(gap['measure']['rail_after'])<.01
        records.append(dict(input_V=v,case=case,input_edges_s=meta['edges_s'],passed_edges_s=sent,
            before_hold_V=old_trial['measure']['rail_after'],same_as_gap=gap['applied'],
            after_hold_V=gap['measure']['rail_after']))
    return records


def costs():
    trial=json.loads((E/'pilot-limits.json').read_text())['parts']
    for k in ('SN74LVC1G74DCUT','CC0805KRX7R9BB104'):
        trial[k]['pieces']+=1
    assert sum(x['pieces'] for x in trial.values())==23
    win=json.loads((E/'receiver-window.json').read_text())['power']
    charge=win['sum_mA']+.025
    assert charge<win['reserved_mA']
    return dict(parts=trial,added_static_mA=.025,sum_mA=charge,remaining_mA=win['reserved_mA']-charge)


def main():
    paths=[Path(__file__),Path(fixture.__file__)]+[E/(n+'.json') for n in ('pilot-replay','pilot-review','receiver-window','pilot-limits')]
    result=dict(hardware_verified=False,release=False,graph=state_graph(),adverse=adverse(),matches=compare(),
         budget=costs(),hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
         scope='One powered session, both resets valid initially. Only the permit memory clears on pilot loss. The first-edge memory must stay set. Use independent supervision, qualified clock levels and valid clear recovery. State graph excludes metastability, supply transitions, a direct injection at the second clock and part faults. No physical reset or authorization circuitry is included. Matches reuse identical decks. No extra analog solves.')
    (E/'first-edge.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(len(result['graph']),len(result['matches']),result['budget']['sum_mA'],result['budget']['remaining_mA'])


if __name__=='__main__':main()
