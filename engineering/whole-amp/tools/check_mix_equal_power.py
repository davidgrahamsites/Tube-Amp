"""Match speaker fundamental power with a silent, adding or opposing tank pickup."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json

from check_loaded_return_mix import AMP, TARGET, child


def match(job):
    sic, diode, start, tank, phase = job
    def point(mv,steps):
        return child([sic,diode,6600,mv,tank,phase,'active',1000,steps])
    low, high = point(start*.95,192), point(start*1.08,192)
    def estimate(low,high):
        fraction=(25-low['fundamental_W'])/(high['fundamental_W']-low['fundamental_W'])
        if not 0<=fraction<=1:
            raise ValueError('25 W outside measured interval')
        return low['pedal_mVpk']+fraction*(high['pedal_mVpk']-low['pedal_mVpk'])
    mid=point(estimate(low,high),192)
    a,b=(low,mid) if mid['fundamental_W']>=25 else (mid,high)
    final=point(estimate(a,b),384)
    trials=[low,high,mid]
    slope=(high['fundamental_W']-low['fundamental_W'])/(high['pedal_mVpk']-low['pedal_mVpk'])
    for _ in range(4):
        error=25-final['fundamental_W']
        if abs(error)<.015:
            break
        trials.append(final)
        next_row=point(final['pedal_mVpk']+error/slope,384)
        slope=(next_row['fundamental_W']-final['fundamental_W'])/(next_row['pedal_mVpk']-final['pedal_mVpk'])
        final=next_row
    if abs(final['fundamental_W']-25)>.015 or abs(final['window_delta_W'])>.02:
        raise ValueError(('power or settling tolerance',final['fundamental_W'],final['window_delta_W']))
    return dict(tank_mVpk=tank,phase_deg=phase,trials=trials,refined=final)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic')
    parser.add_argument('diode')
    args=parser.parse_args()
    target=next(r for r in json.loads(TARGET.read_text())['rows'] if r['primary_ohm']==6600 and r['steps_per_cycle']==384)
    initial=10*target['loaded_drive']['fx_return']['fundamental_Vpk']
    with ThreadPoolExecutor(max_workers=3) as pool:
        cases=list(pool.map(match,[(args.sic,args.diode,initial,i,p) for i,p in [(0,0),(10,0),(10,180)]]))
    (AMP/'simulation/mix-equal-power.json').write_text(json.dumps(dict(checkpoint='CB-196',cases=cases),indent=1)+'\n')
