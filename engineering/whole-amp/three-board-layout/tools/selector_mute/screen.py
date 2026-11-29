"""Run the powered selector, optical interlock and abrupt supply-loss screens."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

import numpy as np
from audio import evaluate
from control import TOOLS, crossings, solve
from motion import command, contacts, optical


def control_case(up, *, fast=0, inductance=3.99, coil=960, v5=5, v12=12, reversal=None, degrees=0):
    return solve(command(up,.025+degrees/360_000,reversal), .13 + degrees/360_000 + (reversal or 0), fast=fast, inductance=inductance,
                 coil_ohm=coil,v5=str(v5),v12=str(v12),reset_gate=True)


def interlock(t,w,relay,shunt):
    _,edges=contacts(t,w['vk2#branch'],relay)
    curve=optical(t,w['vled#branch'],shunt)
    state=np.interp(edges,*zip(*curve))
    full=[tt for tt,v in curve if v==1]
    return dict(events=len(edges),all_shunted=bool(np.min(state)>.999) if len(edges) else None,
                min_conductance_fraction=float(min(state)) if len(state) else None,
                first_contact_minus_first_full_shunt_ms=1000*(edges[0]-min(full)) if edges and full else None,
                last_full_shunt_minus_last_contact_ms=1000*(max(full)-edges[-1]) if edges and full else None)


def timing_case(job):
    up,fast,ind,coil,v5,v12=job
    t,w=control_case(up,fast=fast,inductance=ind,coil=coil,v5=v5,v12=v12)
    rows=[dict(relay=relay,shunt=shunt,**interlock(t,w,relay,shunt))
          for relay,shunt in product(('fast','mean','slow'),('typical','slow'))]
    return dict(up=up,rc_ladder_offset_corner=fast,inductance_H=ind,coil_ohm=coil,
                logic_V=v5,control_V=v12,led_rest_mA=1000*w['vled#branch'][0],motion=rows)


def audio_set(job):
    up,shunt,relay=job
    rows=[]
    for degrees in (0,90,180,270):
        t,w=control_case(up,degrees=degrees)
        ctrl,edges=contacts(t,w['vk2#branch'],relay)
        curve=optical(t,w['vled#branch'],shunt)
        kinds=('quiet','fault','live') if degrees==0 else ('live',)
        for kind,plugged,r in product(kinds,(False,True),(100,470)):
            rows.append(dict(up=up,relay=relay,shunt=shunt,input=kind,phase_deg=degrees,
                             plugged=plugged,throw_ohm=r,
                             buses=evaluate(kind,degrees,plugged,r,shunt,ctrl,edges,curve,7e-6)))
    return rows


def brownout(rail, fall, gated, initial_dirty):
    initial={'v5':5.,'v12':12.,'positive':15.,'negative':-15.}
    options={rail:f'PWL(0 {initial[rail]} .025 {initial[rail]} {.025+fall} 0)'}
    t,w=solve(str(int(initial_dirty)),.085,reset_gate=gated,**options)
    led=w['vled#branch']
    curve=optical(t,led,'slow')
    _,edges=contacts(t,w['vk2#branch'],'fast')
    dark=crossings(t,led,.0004,False)
    entry=next((at for at,val in curve if val==1),None)
    return dict(lost=rail,fall_ms=1000*fall,reset_gated=gated,initial_dirty=initial_dirty,
                led_final_mA=1000*led[-1],led_dark_ms_after_loss=1000*(dark[0]-.025) if dark else None,
                full_shunt_ms_after_loss=1000*(entry-.025) if entry is not None else None,
                first_contact_ms_after_loss=1000*(min(edges)-.025) if edges else None,
                fully_muted_at_end=bool(np.interp(t[-1],*zip(*curve))>.999),
                minimum_shunt_at_contact=float(min(np.interp(edges,*zip(*curve)))) if edges else None)


def summary(rows):
    out=[]
    for r,kind in product((100,470),('quiet','live','fault')):
        group=[x for x in rows if x['throw_ohm']==r and x['input']==kind]
        busrows=[b for x in group for b in x['buses'].values()]
        out.append(dict(throw_ohm=r,input=kind,cases=len(group),worst={k:max(b[k] for b in busrows) for k in busrows[0]}))
    return out


def main():
    with ProcessPoolExecutor(max_workers=4) as workers:
        # Independent supply, RC, copper-resistance and coil inductance endpoints.
        timing=list(workers.map(timing_case,product((False,True),(-1,1),(2.90,3.99),(864.,1056.),
                                                    (4.8,5.2),(11.4,12.6))))
        audio=[row for group in workers.map(audio_set,product((False,True),('typical','slow'),('mean','slow')))
               for row in group]
    losses=[brownout(*job) for job in product(('v5','v12','positive','negative'),(5e-6,.02),(False,True),(False,True))]
    doubles=[]
    for up,ms in product((False,True),(1,3,10,17,19,25,40,60,62,66,80)):
        t,w=control_case(up,reversal=ms/1000)
        doubles.append(dict(up=up,reversal_ms=ms,**interlock(t,w,'slow','slow')))
    refinements=[]
    for r,kind in product((100,470),('fault','live')):
        rows=[row for row in audio if row['throw_ohm']==r and row['input']==kind]
        worst=max(rows,key=lambda row:max(b['contact_motion_peak_V'] for b in row['buses'].values()))
        up,relay,shunt=worst['up'],worst['relay'],worst['shunt']
        t,w=control_case(up,degrees=worst['phase_deg'])
        ctrl,edges=contacts(t,w['vk2#branch'],relay)
        curve=optical(t,w['vled#branch'],shunt)
        fine=evaluate(kind,worst['phase_deg'],worst['plugged'],r,shunt,ctrl,edges,curve,1e-6)
        refinements.append(dict(coarse=worst,fine_1us=fine))
    folder=Path(__file__).resolve().parent
    from check_pedal_loop import MODEL
    from check_buffered_selector import __file__ as selector_source
    sources=[folder/p for p in ('screen.py','motion.py','audio.py','control.py')]+[Path(selector_source),MODEL]
    receipt=dict(checkpoint='CB-149',optical_control='reset-gated candidate',temperature_C=25,
                 imposed_command_s=.025,powered_audio_stop_s=.105,sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
                 timing=timing,rapid_reversals=doubles,losses=losses,audio=audio,worst_by_case=summary(audio),
                 step_refinement=refinements)
    assert len(timing)==64 and len(audio)==192 and len(losses)==32 and len(doubles)==22
    assert all(row['events'] for case in timing for row in case['motion'])
    assert any(not r['fully_muted_at_end'] for r in losses if r['lost']=='v5' and not r['reset_gated'])
    assert all(row['all_shunted'] for case in timing for row in case['motion'])
    assert all(row['all_shunted'] for row in doubles if row['events'])
    assert all(row['fully_muted_at_end'] and (row['minimum_shunt_at_contact'] is None or
               row['minimum_shunt_at_contact'] >= .999) for row in losses if row['reset_gated'])
    path=TOOLS.parent/'review/selector-transfer-mute.json'
    path.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
