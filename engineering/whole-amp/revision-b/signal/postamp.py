"""Rebuild the return and power stage with one winding, one speaker and a fixed feedback tap."""
from pathlib import Path
import json
import sys
import numpy as np

REV=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REV/'power'))
import playing as pl
from warm_net import m,fixture_hash
import check_candidate_feedback as ac
import check_speaker_resonance_load as spk

SPEAKERS={round(q['high_pole_Hz']):q for q in json.loads((m.SIM/'speaker-impedance-band.json').read_text())['models']}
FITS=[w for w in ac.family() if w['accepted']]
CORNERS=pl.CORNERS


def source(folder,point,version='bridge'):
    line=point['line_V']
    d=pl.net(folder,line)
    rails=point['rails']
    assert set(rails)=={'b_main','b_pre','screen_limited','bias_grid'}
    copper=float(pl.rated.one_line(d,'RPA ').split()[-1])/73.25
    if version=='old':
        out=ac.receiver_fixture(d,rails,47,0)
    else:
        out=ac.downstream(d,rails)
        send=d[d.index('Vpos pos15 '):d.index('* Replaced Cblock_pa')]
        assert 'Vpos pos15 0 15' in send and 'X13A' in send and 'R616 ' not in send
        assert 'Xfilter pluslp' in send and 'Rwet_on wettop wetw 1' in send
        assert 'RNO7 FX_RETURN 0 1meg' in send
        send=m.replace_card(send,'RBIAS7')
        assert 'Vdry FX_RETURN 0 DC 0 AC 1\nVwet OUT_BUF 0 0' in out
        out=out.replace('Vdry FX_RETURN 0 DC 0 AC 1\nVwet OUT_BUF 0 0',
            'Vdry test_in 0 DC 0 AC 1\nVdrive test_in low 0\n'+send)
        assert version=='bridge'
    assert all(t in out for t in ('R31 OT_4 NFB_NODE 100000.0','C22 PI_P1 PI_P2',
          'R41 screen_limited EL34_SA 1874','R42 screen_limited EL34_SB 1874','R616 OUT_BUF OUT_AC 560.0'))
    return out,copper


def options(d,copper,verify=True):
    trials=[]
    for w in FITS:
        base=ac.with_winding(d,w,copper)
        diff=ac.verify_terminals(base,w,copper) if verify else None
        trials.append((w,base,diff))
    assert len(trials)==14
    return trials


def loads(tap):
    return [*ac.LOADS,*(('speaker_'+str(k) for k in SPEAKERS) if tap==8 else ())]


def direct(d,tap,pres,load,pi,fb,damp=None):
    trial=ac.winding_element(d,'RV9A',max(1,25000*(1-pres)))
    trial=ac.winding_element(trial,'C22',pi*1.e-12)
    trial=ac.load_circuit(trial,tap,load,SPEAKERS)
    extra=[]
    if fb:extra.append(f'CFB OT_4 NFB_NODE {fb}p')
    if damp:
        rd,cd=damp
        extra.extend([f'Rsnub OT_4 snub {rd}',f'Csnub snub 0 {cd}n'])
    return ac.append_elements(trial,extra)


def sample(folder):
    line=108
    p=folder/'idle-108.json'
    if p.exists():return json.loads(p.read_text())
    print('Temporary check only. Assumed test rails.',flush=True)
    return dict(line_V=line,rails=dict(b_main=343,b_pre=267.11,screen_limited=336,bias_grid=-34.5))


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for ver in ('bridge','old'):
        s,c=source(folder,sample(folder),ver)
        w,d,err=options(s,c,ver=='bridge')[3]
        print(ver,len(s),w['tap'],w['cap_pF'],err,flush=True)
        for l in ('rated',loads(8)[-1]):
            z=ac.measure(direct(d,w['tap'],.5,l,100,12),crosscheck=True)
            print(l,{k:z[k] for k in ('min_gain_margin_dB','min_unity_angle_deg','peak_dB_1k_to_100k','Y_matrix_relative_error','response_dB_vs_1k')},flush=True)
