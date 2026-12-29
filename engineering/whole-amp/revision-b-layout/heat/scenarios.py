"""Resolve one consistent input case and the no-clear fault stimuli without changing KiCad."""
from functools import lru_cache
from pathlib import Path
from positions import doc,Ledger,sha,read,E,R,pcb,NAMES
import audio_loss
import power_loss
import control_loss
import external
import contacts
from collections import Counter

HERE=Path(__file__).resolve().parent
LINES=(108,120,132,198,220,235.4,242)


def files():
    names=['positions','scenarios','audio_loss','power_loss','control_loss','external','contacts','assign',
           'transfer','assembly','influence','solid','exchange','mesh','waveforms','profiles','rectifiers']
    sources=[HERE/(n+'.py') for n in names]
    sources.extend(R/'evidence'/(k+'.json') for k in ['jack-budget','aux-limits','aux-currents','dump','breaker','k3-high'])
    sources.extend(E/x for x in ('b1-positions.csv','power-enable.json','power-enable.npz','loss-wet.json','fit.json','regulator-heat.json','thermal-stack.json'))
    for t in NAMES:
        sources.extend([pcb(t),*[E/(t+'-'+n+'.json') for n in ('geometry','branches','foil','ports')],E/(t+'-ports.npz')])
        if t!='reverb':sources.append(E/(t+'-plane.json'))
    return sources


@lru_cache(maxsize=1)
def bank():
    x=read(E/'loss-rectifier.json')
    assert x['cases']==len(x['rows'])==464
    assert x['source_hash']==sha(R/'evidence/jack-budget.json') and x['reader_hash']==sha(HERE/'rectifiers.py')
    return x['rows']


def record(index,folder=None):
    q=doc('jack-budget')['rows'][index]
    if folder is None or (E/'loss-rectifier.json').exists():
        v=bank()[index]
    else:
        path=folder/'thermal-rectifier'/(q['digest'][:24]+'.json')
        r=read(path)
        v=r['result']
        assert r['inputs']==dict(source_hash=sha(R/'evidence/jack-budget.json'),reader_hash=sha(HERE/'rectifiers.py'))
    assert v['model_hash']==q['digest']
    assert max(abs(b['relative_cross']) for b in v['bus'].values())<.001
    return v


@lru_cache(maxsize=32)
def wave(line,steps=128,profile='reference'):
    assert line in LINES
    path=E/(f'loss-waves-{line:g}-{steps}.json' if profile=='reference' else f'loss-{profile}-{line:g}-{steps}.json')
    row=read(path)
    assert row['line_V']==line and row['steps']==steps
    if profile!='reference':assert row['profile_hash']==sha(HERE/'profiles.py')
    assert row['reader_hash']==sha(HERE/'waveforms.py')
    assert row['reference_hash']==sha(R/'evidence'/row['reference'])
    assert len(row['windows'])==2 and all(t['span_s']==.1 for t in row['windows'])
    return row


def ledger(row,index,bridge,**opts):
    heavy=doc('aux-limits')['rows'][index]['mode']=='expansion_stress'
    s=Ledger(row,index,bridge,heavy,**opts)
    for m in (audio_loss,power_loss,control_loss,contacts,external):m.add(s)
    s.finished()
    assert len(s.lands)==430
    return s


def case(index,folder=None,steps=128,profile='reference',**opts):
    line=doc('jack-budget')['rows'][index]['line_V']
    return ledger(wave(line,steps,profile),index,record(index,folder),**opts)


def full(s):
    return dict(index=s.index,line_V=s.aux['line_V'],mode=s.aux['mode'],steps=s.row['steps'],
            amplifier=s.row.get('profile','reference'),output_W=s.wave['fundamental_W'],
            drive_mVpk=s.row['drive_mVpk'],feedback_pF=s.row['filter_feedback_pF'],
            fixture=s.row['fixture'],auxiliary=s.bridge['model_hash'],cap_ohm=s.cap_R,
            contact_ohm=s.jack_R,high_control_V=s.controller['command_V'],
            coverage=dict(Counter(v['type'] for v in s.lands.values())),
            highest_bridge_cross=max(abs(z['relative_cross']) for z in s.bridge['bus'].values()))


def fault(which):
    assert which in ('both','R803','R804')
    count=2 if which=='both' else 1
    data=max((a for a in doc('dump')['stuck'] if a['feed_count']==count),key=lambda v:v['each_feed_W'])
    p=data['each_feed_W']
    assert abs(p*count+data['R234_W']-13.2*data['current_A'])<1.e-9
    return dict(**data,active=which,bus_V=13.2)


def loadout(s,event=None):
    if not event:return {k:v['W'] for k,v in s.lands.items()}
    # Fault-only transfer from the U4 output, with an ideal held supply and failed interruption.
    active=event['active']
    out={k:None for k in s.lands}
    for k in ('R803','R804'):
        out[k]=event['each_feed_W'] if active in (k,'both') else 0.
    out['J1112']=2*s.jack_R*event['current_A']**2
    return out


def hashes(paths):
    root=R.parent.resolve()
    return {p.resolve().relative_to(root).as_posix():sha(p) for p in paths}
