"""Welded precharge contact, parallel can current and the screen-to-bank commutation paths."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
import models as m


def trial(args):
    folder,case=args
    tag=case['source_V']
    mains=120 if tag<150 else 220
    freq=60 if mains==120 else 50
    model=m.bank.read_model(folder/'us1m')
    cans=case['uF']
    guards=case['paths']
    step=case.get('step_s',20e-6)
    esr=case['esr']
    stats={}
    def install(deck):
        deck=deck.replace('Scut line after_cut','Sbreaker line after_cut')
        deck=m.bank.configure(deck,series=False,factor=1.,leakage=True,selector=mains,
                              corner=-1,heater_fraction=.1,cmd='0',load=96900,front=85050)
        deck=m.reference_loads(deck)
        for key,cap,r in zip(('29','30'),cans,esr):
            deck=m.replace_card(deck,'C'+key,f'Rlead{key} main lead{key} {r}',
                                f'Vcan{key} lead{key} can{key} 0',f'C{key} can{key} 0 {cap}u')
        cards=['Roffguard guard_anode main 1T']
        for j in range(guards):
            cards.append(f'Down{j} guard_anode main DI_US1M')
        deck=m.replace_card(deck,'Dguard',*cards)
        stats['hash']=m.sha256(deck.encode()).hexdigest()
        return deck
    orig=m.sp.cmd
    def save(line):
        if line.startswith('save i(va)'):
            line+=' i(vcan29) i(vcan30) v(can29) v(can30)'
        return orig(line)
    def observe(*unused):
        t=np.array(m.sp.vector('time'))
        bank=np.array(m.sp.vector('v(main)'))
        screen=np.array(m.sp.vector('v(screen)'))
        for key,c,r in zip(('29','30'),cans,esr):
            i=np.array(m.sp.vector(f'i(vcan{key})'))
            v=np.array(m.sp.vector(f'v(can{key})'))
            # Check terminal KVL and integrated charge, starting at first saved point.
            delta=c*1e-6*(v[-1]-v[0])
            q=float(np.trapezoid(i,t))
            error=float(np.max(abs(bank-v-i*r)))
            assert error<1e-5 and abs(q-delta)<.01*max(abs(delta),.001), (error,delta,q)
            stats['C'+key]=dict(peak_V=float(max(v)),peak_A=float(max(abs(i))),heat_J=float(r*np.trapezoid(i*i,t)),
                                  charge_error_C=q-float(delta),series_KVL_V=error)
        stats['screen_max_raw_V']=float(max(screen))
        stats['bank_max_raw_V']=float(max(bank))
        stats['max_raw_guard_A']=float(max(np.array(m.sp.vector('i(vguard)'))))
        return {}
    cut=1/freq+.020 if case['interrupt'] else None
    with patch.object(m.sp,'cmd',save):
        result=m.bank.simulate((mains,90,680.,3.,'closed'),end=.45,bank_factor=1.,film_factor=.9,
            guard_model=model,cut_s=cut,line_scale=tag/mains,supply_change=install,contact_ohm=.05,
            sample_step_s=step,preamp_probe=observe)
    stats.update({k:result[k] for k in ('first_cycle_Arms','guard_peak_reverse_V','guard_max_100ms_A',
                       'guard_i2t_A2s','guard_forward_energy_J','peak_winding_A')})
    print(tag,guards,cans,case['interrupt'],round(stats['screen_max_raw_V'],2),flush=True)
    return dict(case=case,**stats)


def schedule():
    for v in (132,235.4,242):
        for paths in (0,1,2):
            for a,b in ((44.8,44.8),(67.2,67.2),(67.2,44.8)):
                yield dict(source_V=v,paths=paths,uF=[a,b],esr=[.05,.5],interrupt=False)
        for paths in (1,2):
            yield dict(source_V=v,paths=paths,uF=[67.2,44.8],esr=[.5,.05],interrupt=True)
    for paths in (0,1,2):
        yield dict(source_V=132,paths=paths,uF=[44.8,44.8],esr=[.05,.5],interrupt=False,step_s=5e-6)


def main(folder,limit):
    jobs=[(folder,j) for j in list(schedule())[:limit]]
    with ProcessPoolExecutor(2) as pool:
        rows=list(pool.map(trial,jobs))
    if limit:
        return
    assert min(r['first_cycle_Arms'] for r in rows)>.45*1.05
    data=dict(scope='Staged resistance bypass welded closed. 90 degree start with preamp inhibited. Retain 8 H / 75 ohm choke. Guard from raw screen to main. No sharing credit if one diode fails open. Each path sees the full requirement.',
              exclusions='0.05 and 0.5 ohm series resistances are stress assumptions. Ideal source interruption after one cycle plus 20 ms. No contact arc, transformer saturation, parasitic inductance, steady ripple qualification or physical evidence.',
              hardware_verified=False,rows=rows)
    (m.OUT/'weld.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else None)
