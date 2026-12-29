"""Recheck the three selector positions at the six CB-368 idle operating points."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_candidate_feedback import SIM, SP, baseline, receiver_fixture, replay_winding, sweep
from check_feedback_alternatives import compact
from check_hammond_feedback_windings import family, with_winding


def treble(rows):
    controls = {(r['tap'],r['cap_pF'],r['load'],r['presence']):r for r in rows}
    bands = {}
    for hz in ('5000','10000','20000'):
        worst = max(rows,key=lambda r:r['response_dB_vs_1k'][hz])
        high = worst['response_dB_vs_1k'][hz]
        spans = [r['response_dB_vs_1k'][hz]-controls[t,c,l,0]['response_dB_vs_1k'][hz]
                 for (t,c,l,p),r in controls.items() if p==1]
        bands[hz] = dict(max_gain_vs_1k_dB=high,case=[worst[k] for k in ('tap','cap_pF','presence','load')],
                         minimum_cut_to_3dB_screen_dB=max(0.,high-3),
                         presence_full_minus_min_vs_1k_dB=[min(spans),max(spans)])
    return bands


def test(job):
    source, idle, models, xml, tolerances = job
    rails = {n:idle['windows'][-1]['mean_V'][n] for n in ('b_main','b_pre','screen_limited','bias_grid')}
    windings = family()
    def probe(base,end,copper,rp,*_):
        # Run the isolated winding measurement before any valve deck is loaded.
        # Changing C22 and the external feedback capacitor leaves that winding bench identical.
        native = sweep(base,rails,windings,pi_pf=47,feedback_pf=0,dcr_scale=copper)
        if tolerances:
            corners = []
            for pi,fb in product((95,105),(9.4,14.6)):
                trial = sweep(base,rails,windings,pi_pf=pi,feedback_pf=fb,dcr_scale=copper,calibrate=False)
                summary = compact(trial,native)
                # Preserve the limiting conditions. Per-case unity angles and peaks use the CB-365 case columns.
                corners.append(dict(pi_pF=pi,feedback_pF=fb,**summary))
            return dict(mains_V=round(source['mains_V']),corners=corners)
        compare = sweep(base,rails,windings,pi_pf=100,feedback_pf=12,dcr_scale=copper,calibrate=False)
        # The powered idle result measures the same winding and valve currents.
        # Check the operating point of the reduced AC deck at the selected bias.
        wind, = [w for w in windings if w['accepted'] and w['tap']==8 and w['cap_pF']==75]
        fixture = with_winding(receiver_fixture(base,rails,47,0),wind,copper)
        SP.load(fixture)
        SP.cmd('op')
        observed = [(SP.vector(f'v(p{s}_w)')[-1]-SP.vector(f'v(ot_p{s})')[-1])/rp for s in 'ab']
        SP.cmd('destroy all')
        SP.cmd('remcirc')
        expected = [v['plate_A'] for v in idle['windows'][-1]['valves']]
        error = max(abs(a-b) for a,b in zip(observed,expected))
        assert error<.00025,(source['mains_V'],observed,expected)
        return dict(mains_V=round(source['mains_V']),held_rails_V=rails,observed_plate_A=observed,
                    powered_idle_plate_A=expected,max_plate_error_A=error,copper_scale=copper,
                    passive_transfer_relative_error=max(w['bench_complex_relative_error'] for w in windings if w['accepted']),
                    native=compact(native,native),trial=compact(compare,native),
                    native_treble=treble(native),trial_treble=treble(compare))
    return replay_winding(source,'hot_copper',models,xml,probe)['trace']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    parser.add_argument('--tolerance',action='store_true',help='Check the four CB-365 capacitor tolerance corners at each hot idle point.')
    args = parser.parse_args()
    models = args.sic,args.us1g,args.bav,args.us1m
    files = [SIM/n for n in ('hot-bias-idle.json','preamp-winding-restart.json','speaker-impedance-band.json',
                             'output-tap-interface.json','candidate-feedback.json')]
    idle, powered, _, _, reference = [json.loads(p.read_text()) for p in files]
    assert idle['complete'] and idle['trim_ohm']==21000
    rows = [r for r in powered['rows'] if r['params']['preload_ohm']==96900]
    by_line = {round(r['mains_V']):r for r in idle['rows']}
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        # Rebuild the former baseline to verify that enabling hot segment resistance
        # has preserved its cold graph fits, literal decks and measured loop response.
        low, = [r for r in rows if round(r['mains_V'])==198]
        def legacy(base,end,*_):
            actual = sweep(base,reference['held_idle_rails_V'],family())
            assert len(actual)==len(reference['rows'])==162
            assert all(a['deck_sha256']==b['deck_sha256'] and
                       abs(a['peak_dB_1k_to_100k']-b['peak_dB_1k_to_100k'])<1e-6 for a,b in zip(actual,reference['rows']))
            return dict(cold_decks_reproduced=len(actual))
        control = replay_winding(low,'drawing_copper',models,xml,legacy)['trace']
        jobs = [(r,by_line[round(r['mains_V'])],models,xml,args.tolerance) for r in rows]
        with ProcessPoolExecutor(max_workers=2,max_tasks_per_child=1) as pool:
            lines = list(pool.map(test,jobs))
    result = dict(checkpoint='CB-370',hardware_verified=False,trim_ohm=21000,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                  scope='Nominal compensation components. Three taps, three Presence positions, resistive and '
                        'reactive cable loads, including two free-air speaker extrapolations on the 8 Ω tap. '
                        'CB-368 idle rails and assumed hot drawing copper. Speaker sound and physical loop stability are unmeasured.',
                  rows=sorted(lines,key=lambda r:r['mains_V']),**control)
    target = SIM/'hot-feedback-envelope.json'
    if args.tolerance:
        target = SIM/'hot-feedback-tolerances.json'
        result['scope'] = 'CB-365 compensation tolerance corners at the six powered CB-368 hot idle points. '
        result['scope'] += 'Each case uses the matching selector load and fixed 4 Ω feedback. Cabinet acoustics and hardware stability remain unmeasured.'
    target.write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
