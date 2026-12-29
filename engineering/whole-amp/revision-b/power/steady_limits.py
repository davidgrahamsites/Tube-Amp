"""Read both settled windows and both time steps at each line voltage. Preserve failed attempts."""
from pathlib import Path
import json
import rating
from rating_windows import E,LINES,sha,read,close,files,pair,common


def identify():
    d=read(E/'output-source.json')
    assert not d['release'] and not d['hardware_verified']
    files(d['scripts'])
    assert [v['line_V'] for v in d['rows']]==list(LINES)
    return {q['line_V']:q for q in d['rows']}


def line_result(v,identity,ripple):
    base=E/f'combined-offCguard-{v}.json'
    d=read(base)
    assert identity['origin']==sha(base)
    assert d['line_V']==v and d['controls']==[270,22,12000,4.7,2200]
    assert not d['hardware_verified'] and not d['release']
    files(d['hashes'])
    runs=d['runs']
    assert len(runs)==identity['attempts']==(4 if v==242 else 2)
    a,b=runs[-2:]
    assert pair([a,b],d['drive_mVpk'])==identity['sha256']['resistor']
    assert a['initial_slow_nodes_V']==b['initial_slow_nodes_V']
    assert a['RPA_ohm']==b['RPA_ohm']==90.52235
    for r in runs:
        assert r['line_V']==v and r['loop_pF']=='offCguard'
        for u,end in zip(r['last_four_100ms'],(.6,.7,.8,.9),strict=True):
            close(u['end_s'],end)
            assert 0<u['power_W']<=u['total_AC_W']+.000001
    trial=rating.assess(a,b)
    assert d['checks']==trial and trial['audio_and_winding_only']
    m=common([r['steady_winding_sensor'] for r in (a,b)],v)
    assert m['within_current']
    for k,x in m['sensors'].items():close(trial[k],x)
    # Reconstruct the budget from the exported windows, including the preceding block.
    def power(r,k=-1):
        return r['last_four_100ms'][k]['power_W']
    bound=abs(power(b)-25)+abs(power(b)-power(a))+max(abs(power(r)-power(r,-2)) for r in (a,b))
    close(bound,trial['upper_error_W'])
    assert bound<=.025 and max(bl['distortion_pct'] for r in (a,b)
                   for bl in r['last_four_100ms'][-2:])<5.
    previous=read(E/f'combined-offC-{v}.json')
    old=previous['runs'][-2]
    assert old['input_mVpk']==runs[0]['input_mVpk']==previous['drive_mVpk']
    assert old['steps_per_cycle']==runs[0]['steps_per_cycle']==128
    close(power(old),d['matched_128_W']['before'])
    close(power(runs[0]),d['matched_128_W']['after'])
    initial=None
    if v==242:
        initial=rating.assess(*runs[:2])
        assert not initial['meets_25W'] and initial['below_5pct']
    current=[2*r['last_four_100ms'][-1]['bank_and_pass']['equal_56uF_each_A']['AC_rms'] for r in (a,b)]
    item,=[u for u in ripple['sources'] if u['file']==base.name]
    assert item['total_AC_rms_A']==current and item['sha256']==sha(base)
    return dict(line_V=v,drive_mVpk=d['drive_mVpk'],fundamental_W=power(b),
           final_ac_W=b['last_four_100ms'][-1]['total_AC_W'],original_mVpk=old['input_mVpk'],
           first_128_change_W=power(runs[0])-power(old),first_seed_equal=runs[0]['initial_slow_nodes_V']==old['initial_slow_nodes_V'],
           initial_242=initial,checks=trial,stress=m,max_bank_A=max(current),sha256=sha(base))


def main():
    ids=identify()
    bank=read(E/'parallel-ripple.json')
    rows=[line_result(v,ids[v],bank) for v in LINES]
    close(max(q['max_bank_A'] for q in rows),bank['max_total_A'])
    fail=read(E/'abort-198.json')
    assert fail['passed'] is False and fail['elapsed_sim_s']<fail['requested_s'] and fail['failed_steps_per_cycle']==256
    assert fail['first_128']['input_mVpk']!=rows[3]['drive_mVpk']
    report=dict(release=False,hardware_verified=False,rows=rows,
             scope='Seven independent drive settings. Warm 1 kHz into an 8 ohm resistor. The 1500 and 820 pF filter, fixed R909, earlier bias model and off-state approximation remain in place. Use the rating for this circuit only.',
             sources={a.name:sha(a) for a in (E/'output-source.json',E/'parallel-ripple.json',E/'abort-198.json',
                 Path(__file__),Path(rating.__file__),Path(__file__).with_name('rating_windows.py'))},
             records=len(rows)*2,detector_comparisons=len(rows)*2*12,
             solver_samples=sum(x['stress']['samples'] for x in rows))
    (E/'output-limits.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print(report['records'],report['detector_comparisons'],report['solver_samples'])


if __name__=='__main__':main()
