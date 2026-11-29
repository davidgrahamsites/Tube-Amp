"""Compare PA340 input-protection parts in the loaded return and in a local rail fault."""
import argparse
from hashlib import sha256
import json
import math
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import numpy as np

from check_pa_rail_loss import MODULE, network, pedal, replace_line

BAV199_SHA = '02fa139632be8876485863198d61fd3dddc077c9732c8d6565dd425709165ff8'
GAIN_LIMIT_DB = .5
THD_LIMIT_PCT = 1.


def vendor_model(path, checksum, name):
    raw = Path(path).read_bytes()
    assert sha256(raw).hexdigest() == checksum
    lines = raw.decode().splitlines()
    start, = [i for i,line in enumerate(lines) if line.upper().startswith('.MODEL '+name+' ')]
    return '\n'.join(lines[start:]).strip()


def build(job):
    sic, us1g, bav199, standard, stack, rails, rail, hz = job
    with patch.object(pedal.original, 'SPEC', pedal.specification(pedal.PAIR)):
        netlist = pedal.deck(sic, us1g, pedal.RESISTANCE, pedal.PARTS[3], pedal.PARTS[2],
                             'loaded', 300, 1000, input_caps=pedal.PARTS[:2])
    netlist = network(netlist, 'split47')
    if standard:
        # Two 1.50 Mohm arms in series above the 274 kohm lower arm.
        for a,b in [('1.41meg','1.50meg'),('256.4k','274k'),('9.6k','9.53k'),('2.526k','2.55k')]:
            for line in list(netlist.splitlines()):
                if line.startswith(('RB1 ','RB2 ','RB3 ','RG ','RGDC ')) and line.endswith(' '+a):
                    netlist = replace_line(netlist,line,line[:-len(a)]+b)
    extra = [vendor_model(us1g, pedal.DIODE_SHA, 'DI_US1G'),
             vendor_model(bav199, BAV199_SHA, 'DI_BAV199')]
    for a,b in (('plus','minus'),('minus','plus')):
        if stack==1:
            extra.append(f'Ddiff_{a} {a} {b} DI_BAV199')
        elif stack==2:
            extra.extend((f'Ddiff_{a}1 {a} diff_{a} DI_BAV199',
                          f'Ddiff_{a}2 diff_{a} {b} DI_BAV199'))
    for pin in ('plus','minus'):
        if rails in ('upper','both'):
            extra.extend((f'Dupper_{pin}1 {pin} hi_{pin} DI_US1G',
                          f'Dupper_{pin}2 hi_{pin} chiprail8 DI_US1G'))
        if rails=='both':
            extra.extend((f'Dlower_{pin}1 0 lo_{pin} DI_US1G',
                          f'Dlower_{pin}2 lo_{pin} {pin} DI_US1G'))
    assert netlist.rstrip().endswith('.end')
    netlist = netlist.rstrip()[:-4]+'\n'+'\n'.join(extra)+'\n.end\n'
    if hz:
        netlist = replace_line(netlist, 'VINPUT input6 0 0', f'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 {hz})')
        netlist = replace_line(netlist, 'VREC supply 0 300', f'VREC supply 0 {rail}')
    else:
        netlist = replace_line(netlist, 'VREC supply 0 300', f'VREC supply 0 PWL(0 {rail} 1m {rail} 2m 0)')
    return netlist


def capacitor_corner(deck, leakage_uA, direction, capacitance_uF, bottom_kohm, rf_tolerance):
    # Move the signal through a PA input offset source. Oppose the feedback and input
    # arms to exercise the two gain extremes. This is a selected corner, not a yield estimate.
    deck = replace_line(deck, 'XPOWER plus minus chiprail8 0 raw cc1 cc2 PA340',
                        f'VOS plus_err plus {direction*.055}\nXPOWER plus_err minus chiprail8 0 raw cc1 cc2 PA340')
    for ref in ('RB1','RB2','RB3','RF1','RF2','RG','RGDC','RSEP1','RSEP2'):
        line, = [l for l in deck.splitlines() if l.startswith(ref+' ')]
        nominal = {'RB1':1.5e6,'RB2':bottom_kohm*1000,'RB3':1.5e6,'RF1':24e3,'RF2':24e3,
                   'RG':2550,'RGDC':9530,'RSEP1':24e3,'RSEP2':24e3}[ref]
        sign = 1 if ref in ('RB2','RF1','RF2') else -1
        spread = rf_tolerance if ref in ('RF1','RF2') else .01
        deck = replace_line(deck,line,line.rsplit(' ',1)[0]+f' {nominal*(1+sign*direction*spread)}')
    return replace_line(deck,'CG cg 0 47u',
                        f'RCGLOSS cg cap_internal 2.83\nCG cap_internal 0 {capacitance_uF}u\n'
                        f'BCGLEAK cap_internal 0 I={leakage_uA}u*tanh(v(cap_internal)/5)')


def measure(job, *, capacitor=None):
    sic, us1g, bav199, standard, stack, rails, rail, hz = job
    assert sha256(Path(sic).read_bytes()).hexdigest()==pedal.MODEL_SHA
    deck = build(job)
    if capacitor is not None:
        deck = capacitor_corner(deck,*capacitor)
    row = dict(standard_values=standard, diff_junctions_per_direction=stack, rail_clamps=rails,
               rail_V=rail, frequency_Hz=hz, attempts=[])
    if capacitor is not None:
        row.update(leakage_uA=capacitor[0],corner_sign=capacitor[1],cap_uF=capacitor[2],bottom_kohm=capacitor[3],rf_tolerance=capacitor[4],series_loss_ohm=2.83)
    nodes = ('v(plus)','v(minus)','v(chiprail8)','v(preout)','v(fx_return)','v(cg)')
    # Require the full requested time interval; solver aborts can otherwise look like valid short traces.
    for method,samples in [('gear',500),('trap',400),('gear',900)]:
        chosen=deck.replace('.options method=trap maxord=2',f'.options method={method} maxord=2')
        spice=pedal.gain.sp
        spice.load(chosen)
        spice.cmd('save '+' '.join(nodes))
        stop,step=(24/hz,1/(samples*hz)) if hz else (.008,.001/samples)
        spice.cmd(f'tran {step} {stop} 0 {step}')
        t=np.array(spice.vector('time'))
        row['attempts'].append(dict(method=method,samples=samples,end_s=float(t[-1]) if len(t) else None))
        if len(t) and t[-1]>=stop*(1-1e-8):
            break
        spice.cmd('destroy all')
    else:
        row['complete']=False
        return row
    plus,minus,vs,pa,dry,cap=(np.array(spice.vector(n)) for n in nodes)
    assert all(np.isfinite(v).all() for v in (plus,minus,vs,pa,dry,cap))
    cm=(plus+minus)/2
    row.update(complete=True,deck_sha256=sha256(chosen.encode()).hexdigest(),
               initial_PA_V=float(pa[0]),initial_gain_cap_V=float(cap[0]),
               max_differential_V=float(max(abs(plus-minus))),
               max_plus_above_rail_V=float(max(plus-vs)),max_minus_above_rail_V=float(max(minus-vs)),
               max_CM_above_rail_V=float(max(cm-vs)),min_CM_above_ground_V=float(min(cm)),
               min_plus_above_ground_V=float(min(plus)),min_minus_above_ground_V=float(min(minus)))
    if hz:
        grid=np.linspace(stop-3/hz,stop,3072,endpoint=False)
        phase=2*math.pi*hz*(grid-grid[0])
        row['PA']=pedal.spectrum(np.interp(grid,t,pa),phase)
        row['receiver']=pedal.spectrum(np.interp(grid,t,dry),phase)
        gain_db=20*math.log10(row['PA']['fundamental_Vpk']/135)
        row.update(gain_error_dB=gain_db,audio_pass=abs(gain_db)<=GAIN_LIMIT_DB and row['PA']['thd_pct']<THD_LIMIT_PCT)
    else:
        assert abs(vs[-1])<.001 and abs(vs[0]-rail)<.001
        row['both_pins_between_supplies']=bool(max(plus-vs)<=0 and max(minus-vs)<=0 and min(plus)>=0 and min(minus)>=0)
        row['inside_input_ratings']=bool(row['max_differential_V']<=16 and max(cm-vs)<=0 and min(cm)>=0)
    spice.cmd('destroy all')
    return row


def static_faults(models):
    results = []
    for rail in (300, 350):
        job = (*models, True, 2, 'both', rail, 1000)
        base = replace_line(build(job), 'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 1000)', 'VINPUT input6 0 0')
        for branch in ('nominal','RB1','RB2','RGDC','RG','C923','PA output'):
            states = ['intact'] if branch=='nominal' else (['rail','ground'] if branch=='PA output' else ['open','short'])
            for state in states:
                deck = base
                if branch=='PA output':
                    # Force the feedback takeoff to a rail; omit the PA output stage's short current.
                    deck = replace_line(deck,'VCHIP raw preout 0',f'VSTUCK preout 0 {rail if state=="rail" else 0}')
                elif branch=='C923':
                    deck = replace_line(deck,'CG cg 0 47u', 'CG cg 0 1f' if state=='open' else 'RCGSHORT cg 0 1m')
                elif branch!='nominal':
                    line, = [l for l in deck.splitlines() if l.startswith(branch+' ')]
                    deck = replace_line(deck,line,line.rsplit(' ',1)[0]+' '+('1e12' if state=='open' else '1m'))
                sp=pedal.gain.sp
                sp.load(deck)
                sp.cmd('op')
                vals = {n: float(sp.vector('v('+n+')')[0]) for n in ('plus','minus','cg','preout','rfmid','tap','chiprail8')}
                assert all(math.isfinite(v) for v in vals.values())
                results.append(dict(rail_V=rail,branch=branch,state=state,pins_V=vals,
                                    RF1_W=(vals['preout']-vals['rfmid'])**2/24000,
                                    RF2_W=(vals['rfmid']-vals['minus'])**2/24000,
                                    cap_present=branch!='C923',diff_V=abs(vals['plus']-vals['minus']),
                                    deck_sha256=sha256(deck.encode()).hexdigest()))
                sp.cmd('destroy all')
    return results


def measure_cap_job(args):
    job, capacitor = args
    return measure(job, capacitor=capacitor)


def run(models):
    profiles=[(False,0,'none'),(True,0,'none'),(True,1,'none'),(True,2,'none'),
              (True,0,'upper'),(True,2,'upper'),(True,2,'both')]
    jobs=[(*models,*profile,rail,hz) for profile in profiles for rail,hz in
          ((300,20000),(320,0),(300,20),(320,20000),(300,1000))]
    with get_context('spawn').Pool(3,maxtasksperchild=1) as pool:
        rows=pool.map(measure,jobs,chunksize=1)
    cap_jobs=[((*models,True,2,'both',300,hz),(leak,sign,37.6,274,.01))
              for hz in (20,20000) for leak in (0,47,141,282) for sign in (-1,1)]
    cap_jobs += [((*models,True,2,'both',300,hz),(leak,sign,19.8,bottom,.01))
                 for bottom in (267,274) for hz in (20,20000) for leak in (1,10)
                 for sign in (-1,1)]
    # Bound 1% initial tolerance plus PR03's 250 ppm/K from 25 to 85 C.
    cap_jobs += [((*models,True,2,'both',300,hz),(leak,sign,19.8,267,.02515))
                 for hz in (20,20000) for leak in (1,10) for sign in (-1,1)]
    with get_context('spawn').Pool(3,maxtasksperchild=1) as pool:
        cap_rows=pool.map(measure_cap_job,cap_jobs,chunksize=1)
    result=dict(checkpoint='CB-162',temperature_C=85,source_Vpk=1.35,PA_target_Vpk=135,
                gain_limit_dB=GAIN_LIMIT_DB,THD_limit_pct=THD_LIMIT_PCT,
                fault='320 V charged operating point; silent input; stiff local rail falls in 1 ms; 6 ms after fall; +/-15 V rails remain present.',
                vendor_sha256={'BAV199':BAV199_SHA,'US1G':pedal.DIODE_SHA,'SiC':pedal.MODEL_SHA},rows=rows,capacitor_corners=cap_rows,static_faults=static_faults(models))
    assert all(row['complete'] for row in rows+cap_rows)
    assert len(rows)==35 and len(cap_rows)==40 and len(result['static_faults'])==26
    assert all(row['audio_pass'] for row in cap_rows if row['cap_uF']==19.8 and row['rf_tolerance']==.01)
    assert any(not row['audio_pass'] for row in cap_rows if row['cap_uF']==37.6 and row['leakage_uA']==141)
    protected, = [r for r in rows if r['frequency_Hz']==0 and r['rail_clamps']=='both']
    assert protected['max_differential_V']<1 and not protected['both_pins_between_supplies']
    (MODULE/'review/pa-input-clamps.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic_model','us1g_model','bav199_model'):
        parser.add_argument(name)
    run(tuple(vars(parser.parse_args()).values()))
