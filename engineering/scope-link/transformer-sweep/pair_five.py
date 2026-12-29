"""Match loaded output and driven winding by frequency, level, direction and time base."""
import csv
import json
import math
import sys
from pathlib import Path

from fit_input import save_table
from five_input import BASES, LEVELS, step


def db(ratio):
    return 20*math.log10(ratio)


def stopped(record):
    return len(record)==2 and {r['channel'] for r in record}=={1,2} and all(
        r['outputOn'] is False for r in record)


def check_shutdown(root):
    for stem in ['before', 'after']:
        assert stopped(json.loads((root/(stem+'.json')).read_text()))
    query = json.loads((root/'independent.jsonl').read_text())
    assert stopped(query['reading'])


def matched(root, paired, partial=False):
    rows,summary = [],[]
    if not partial:
        check_shutdown(root)
    for hz,us in BASES.items():
        outputs = paired/('bass' if hz in (20,40) else 'series')
        check_shutdown(outputs)
        group=[]
        for k,mv in enumerate(LEVELS,1):
            code = f'{hz}-{k}'
            path = root/(code+'-fit.json')
            if partial and not path.is_file(): break
            low = json.loads(path.read_text())
            if not partial:
                assert step(root,code)==low
            high = json.loads((outputs/(code+'-fit.json')).read_text())
            for point in (low,high):
                assert (point['step'],point['hz'],point['us'],point['mv'])==(code,hz,us,mv)
            gain = high['vpp']/low['vpp']
            clips = [out['vpp']/inp['vpp'] for out in high['frames'] for inp in low['frames']]
            if k==1:
                ref = gain
                codes = low['codes']
                start = high['vpp']
                initial = low['vpp']
                floor,ceil = min(clips),max(clips)
            out_db = db(high['vpp']/start*LEVELS[0]/mv)
            in_db = db(low['vpp']/initial*LEVELS[0]/mv)
            raw_track = db(high['vpp']/start*codes/low['codes'])
            change=db(gain/ref)
            assert abs(out_db-in_db-change)<1e-7
            group.append(dict(step=code,hz=hz,mVpp=mv,vin_rms=low['vrms'],vout_rms=high['vrms'],
                gain=gain,change_dB=change,in_track_dB=in_db,out_track_dB=out_db,
                raw_change_dB=raw_track,frame_min_dB=db(min(clips)/ceil),frame_max_dB=db(max(clips)/floor),
                input_displays=low['n'],output_displays=high['n'],output_run=outputs.name))
        rows.extend(group)
        if len(group)!=7: continue
        top = group[5]
        a,b = group[0],group[6]
        ramp = group[:6]
        worst = min(r['change_dB'] for r in ramp)
        summary.append(dict(hz=hz,first_gain=a['gain'],top_gain=top['gain'],vin_rms=top['vin_rms'],
            vout_rms=top['vout_rms'],top_dB=top['change_dB'],min_dB=worst,
            min_raw_dB=min(r['raw_change_dB'] for r in ramp),
            min_frames_dB=min(r['frame_min_dB'] for r in ramp),
            top_vs_return_dB=db(top['gain']/b['gain']),return_dB=b['change_dB'],
            in_track_dB=top['in_track_dB'],out_track_dB=top['out_track_dB'],
            drop_1dB=any(r['change_dB']<=-1 for r in ramp)))
    return rows,summary


if __name__=='__main__':
    root,paired=map(Path,sys.argv[1:3])
    preview='--preview' in sys.argv
    data,bands=matched(root,paired,preview)
    for r in data:
        print('%-6s %6.2f mV RMS, %.4f V RMS, %.3fx, %+.3f dB, raw %+.3f dB' %
              (r['step'],1000*r['vin_rms'],r['vout_rms'],r['gain'],r['change_dB'],r['raw_change_dB']))
    print(len(data),'matched points.',len(bands),'complete ramps.')
    if not preview:
        assert len(data)==35 and len(bands)==5
        save_table(root/'matched.csv',data)
        save_table(root/'summary.csv',bands)

