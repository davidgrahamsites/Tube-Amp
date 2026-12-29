"""Check the cold archive or reduce a matching private Drive trace. No simulator startup."""
import argparse
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import platform
import re
import sys

import numpy as np
import branch_guard
import charge_guard
import home_load
import input_level
import intervals
import moments
import pulse_heat
import quadrature
import rail_balance
import refinement
import steering
import stress
import terminals

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
REV = PARENT.parent/'revision-b'
SIM = PARENT.parent/'simulation'
OUT = HERE/'evidence'
BASELINE='3fa3c8cfcca8cd43328ccc9125b6860845dfb89d0939af00695ce7874e8a5388'
sys.path.insert(0, str(REV/'power'))
sys.path.append(str(PARENT.parent/'tools'))
import check_residual_monitor
import pulse_windows
import socket_meter


def digest(path):
    with path.open('rb') as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(2**20), b''):
            h.update(chunk)
        return h.hexdigest()


def compare(left, right, node='root'):
    """A new math library may round individual products differently."""
    if isinstance(left,dict):
        assert left.keys() == right.keys(), node
        for key,val in left.items():
            compare(val,right[key],node+'/'+key)
    elif isinstance(left,list):
        assert len(left)==len(right), node
        for index,(a,b) in enumerate(zip(left,right)):
            compare(a,b,node+'/'+str(index))
    elif isinstance(left,float):
        assert isclose(left,right,rel_tol=2e-10,abs_tol=1e-12), (node,left,right)
    else:
        assert left==right, (node,left,right)


def package(new, file, verify):
    if verify:
        compare(json.loads(file.read_text()),new)
    else:
        out = json.dumps(new,indent=1,allow_nan=False,ensure_ascii=False)+'\n'
        temp = file.with_suffix('.part')
        temp.write_text(out)
        temp.replace(file)


def profiles(record,budgets=None):
    output = {}
    for file in sorted((PARENT/'evidence').glob('loss-*-*-*.json')):
        key = file.stem[5:]
        if not re.fullmatch(r'(clean|drive|half|quiet|waves)-[\d.]+-\d+',key):
            continue
        d = record(file)
        mode = d.get('profile','waves')
        assert key == f"{mode}-{d['line_V']:g}-{d['steps']}"
        assert not d['release'] and not d['hardware_verified']
        reference=REV/'evidence'/d['reference']
        assert d['reference_hash']==digest(reference)
        input_level.check_receipt(d,json.loads(reference.read_text()))
        assert d['reader_hash']==digest(PARENT/'heat/waveforms.py')
        if 'profile_hash' in d:
            assert d['profile_hash']==digest(PARENT/'heat/profiles.py')
        if 'raw_sha256' in d:
            assert d['capture_script']==digest(PARENT/'heat/drive_terminals.py')
            assert d['coarse_profile']==digest(PARENT/'evidence/loss-drive-220-64.json')
        win = [moments.window(w) for w in d['windows']]
        if budgets is not None:
            budgets[key]=[rail_balance.reduce(raw,summary) for raw,summary in zip(d['windows'],win,strict=True)]
        assert len(win)==2 and abs(win[1]['end_s']-win[0]['end_s']-.1)<1e-9
        assert all(w['max_step_us']<=1000.01/d['steps'] for w in d['windows'])
        output[key] = dict(line_V=d['line_V'],steps=d['steps'],scheme=mode,
            drive_mVpk=d['drive_mVpk'],fixture=d['fixture'],filter_pF=d['filter_feedback_pF'],
            vectors=d.get('vectors',[]),samples=d.get('samples'),raw_sha256=d.get('raw_sha256'),
            windows=win)
    clean = ['clean-220-64','waves-220-128','waves-220-256']
    assert len({output[k]['fixture'] for k in clean}) == 1
    assert output['drive-220-64']['fixture'] != output[clean[0]]['fixture']
    return output


def summary(profiles):
    ends = [(key,w) for key,p in profiles.items() for w in p['windows']]
    legs = [(key,side,w['end_s'],w[side]) for key,w in ends for side in ('V5','V6')]
    maxima = {}
    for field in ('plate_terminal_W','screen_terminal_W','covariance_bound_W','feed_peak_W',
                  'feed_resistor_W','limiter_W','bypass_rms_A','shunt_mean_A','shunt_peak_A',
                  'shunt_W','grid_stopper_W','grid_stopper_peak_V','terminal_error_A','grid_node_error_A'):
        items = [q for q in legs if q[3][field] is not None]
        key,side,t,row = max(items,key=lambda q: abs(q[3][field]))
        maxima[field] = dict(profile=key,side=side,end_s=t,magnitude=abs(row[field]))
    return dict(profiles=len(profiles),windows=len(ends),tube_windows=len(legs),max_abs=maxima,
        terminal_current_within_1uA=sum(abs(r['terminal_error_A'])<1e-6 for _,_,_,r in legs),
        monitor_current_max_abs_A=max(abs(w['monitor_error_A']) for _,w in ends),
        above_comparisons=dict(plate=sum(r['plate_terminal_W']>25 for _,_,_,r in legs),
            screen=sum(r['to_8W_min_W']<0 for _,_,_,r in legs),
            cathode_mean=sum(r['shunt_mean_A']>.15 for _,_,_,r in legs),
            shunt_abs_peak_over_150mA=sum(r['shunt_peak_A']>.15 for _,_,_,r in legs)))


def traces(profiles, folder, verify):
    results = {}
    file = OUT/'terminals.json'
    for name,p in profiles.items():
        if not p['raw_sha256']:
            continue
        scripts={Path(m.__file__).name:digest(Path(m.__file__)) for m in
                 (terminals,intervals,pulse_heat,quadrature,steering,socket_meter,pulse_windows)}
        if folder is not None:
            deck = folder/f"basis-{p['line_V']:g}.cir"
            pulse_windows.nodes(deck.read_text())
            raw = folder/f"drive-terminals-{p['line_V']:g}-{p['steps']}.npz"
            assert digest(raw)==p['raw_sha256']
            with np.load(raw, allow_pickle=False) as capture:
                data = {k:capture[k] for k in capture.files}
            r = terminals.reduce_capture(data,p,pulse_windows,socket_meter)
            r.update(raw_sha256=p['raw_sha256'],model=pulse_windows.REFERENCE,scripts=scripts,
                     basis=digest(deck),hardware_verified=False,release=False,
                     integration=quadrature.check(data,pulse_windows,r,p),
                     monitor=steering.monitor(data),display=steering.cycle(data,pulse_windows),
                     timing=pulse_heat.sweep(data,pulse_windows))
        else:
            assert file.is_file(), 'Supply the capture for the first reduction.'
            prior=json.loads((OUT/'current.json').read_text())
            assert prior['sources'][str(file.relative_to(PARENT.parent))]==digest(file)
            r = json.loads(file.read_text())[name]
        assert (p['raw_sha256'],p['fixture'],scripts,pulse_windows.REFERENCE)==(
            r['raw_sha256'],r['fixture'],r['scripts'],r['model'])
        assert not r['hardware_verified'] and not r['release']
        assert r['timing']['samples']==r['samples']==p['samples']
        assert len(r['windows'])==2 and len(r['RC'])==12
        for t,w in zip(r['windows'],p['windows']):
            assert t['end_s']==w['end_s']
            for side in ('V5','V6'):
                leg,cache = t[side],w[side]
                assert abs(leg['screen_terminal_W']-cache['screen_terminal_W'])<=cache['covariance_bound_W']+1e-10
                assert abs(leg['plate_conduction_W']+leg['plate_pin_minus_conduction_W']-cache['plate_terminal_W'])<1e-8
                assert abs(leg['frozen_feed'][3]['screen_W']-leg['screen_conduction_W'])<1e-8
        results[name] = r
    if results:
        package(results,file,verify or folder is None)
    return results


def main():
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled.')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify',action='store_true')
    ap.add_argument('--raw-dir',type=Path)
    opts = ap.parse_args()
    sources = {}
    def register(path):
        sources[str(path.relative_to(PARENT.parent))] = digest(path)
    def record(path):
        register(path)
        return json.loads(path.read_text())
    for module in (moments,stress,terminals,pulse_windows,socket_meter,branch_guard,charge_guard,
                   check_residual_monitor,intervals,pulse_heat,quadrature,refinement,steering,rail_balance,
                   home_load,input_level):
        register(Path(module.__file__))
    register(Path(__file__).resolve())
    records = {}
    for root,names in [(REV/'evidence',('grid-faults','grid-joint','pulse-limits','screen-limits',
                                         'screen-drain','socket-paths','grid-contact','grid-change','grid-angle',
                                         'monitor-range','monitor-paths')),
                       (SIM, ('jj-el34-transfer','fast-cathode-trip','screen-guard-drive'))]:
        for name in names:
            records[name] = record(root/(name+'.json'))
    assert digest(SIM/'models/6ca7s.inc')==records['jj-el34-transfer']['model_sha256']
    limits = stress.stresses(records,pulse_windows.currents)
    budgets={}
    rows = profiles(record,budgets)
    schedule=REV/'evidence/wire-check.csv'
    register(schedule)
    assert digest(OUT/'review.json')==BASELINE
    frozen=record(OUT/'review.json')
    for key,row in frozen['profiles'].items():
        compare(row,rows[key],key)
    for rel,digest_old in frozen['sources'].items():
        if rel.endswith('.json') or rel.endswith('.csv'):
            assert sources.get(rel)==digest_old,rel
    compare(frozen['summary'],summary(frozen['profiles']))
    compare({key:v for key,v in frozen['comparisons'].items() if key!='branch'},limits)
    with schedule.open(encoding='utf-8-sig',newline='') as stream:
        limits['branch']=branch_guard.study(rows,records,csv.DictReader(stream),check_residual_monitor)
    checks = summary(rows)
    direct = traces(rows,opts.raw_dir,opts.verify)
    if direct:
        register(OUT/'terminals.json')
    offer='../component-selection/current-build/speaker-load-offer.json'
    offer_path=PARENT.parent/offer
    sources[offer]=digest(offer_path)
    load=home_load.compare(json.loads(offer_path.read_text()),budgets)
    report = dict(hardware_verified=False,release=False,sources=sources,
        scope='Additional warm cases only. Combine with review.json for all profiles. Summary uses both sets.',
        branch=limits['branch'],profiles={k:v for k,v in rows.items() if k not in frozen['profiles']},
        summary=checks,grids=refinement.grids(rows),pending_runs=refinement.remaining(rows),
        power_paths=budgets,rail_checks=rail_balance.summary(budgets,rows),home_load=load,
        half_clean=input_level.compare(rows,budgets))
    package(report,OUT/'current.json',opts.verify)
    print('Verification' if opts.verify else 'Rebuild',platform.python_version(),np.__version__)
    print('Profiles',len(rows),'tube windows',checks['tube_windows'],'terminal captures',len(direct))
    print('Current residual max A',checks['max_abs']['terminal_error_A']['magnitude'])
    print('Over comparison by quantity',checks['above_comparisons'])
    print('Grid faults over 25 W',limits['bias']['over_25W'],'of',limits['bias']['count'])


if __name__=='__main__':
    main()
