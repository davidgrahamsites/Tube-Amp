"""Collect dated numerical envelopes for conductor checks. Do not mix RMS and fault peaks."""
import json
from geometry import E, REV, sha
from metal import track_mohm,via_mohm

OLD=REV.parent/'three-board-layout/review/rectifier-feed-copper.json'


class Read:
    def __init__(self):
        self.inputs={}

    def __call__(self,k):
        path=E/(k+'.json')
        self.inputs[path.name]=sha(path)
        data=json.loads(path.read_text())
        assert not data.get('hardware_verified')
        return data


def hot_feed(data):
    rows=data['applied']
    assert len(rows)==464 and len(rows)==data['selection']['count']
    assert {r['digest'] for r in rows}=={r['row']['digest'] for r in data['cases']}
    assert all(r['checks']['coupled'] for r in rows)
    assert all(r['checks']['target'] for r in rows)
    previous=json.loads(OLD.read_text())
    length,width=previous['feed_pair_length_mm'],previous['feed_pair_width_mm']
    old=track_mohm(length,width,70,t=100,narrow=0)
    assert abs(old-.6531873671793982)<1e-10
    examples=[]
    # Same current. Give no heat credit for lower regulator input voltage.
    # The last case replaces a short section with a hypothetical long link.
    for um in [30,60]:
        for mm,w,barrels in [(length,width,0),(100,2.4,2),(200,.8,2)]:
            loss=track_mohm(mm,w,um)+barrels*via_mohm()
            extra=max(0.,loss-old)
            values=[r['U4_V']-r['max_feed_A']*extra/1000 for r in rows]
            examples.append(dict(thickness_um=um,length_mm=mm,width_mm=w,
                via_count=barrels,path_mohm=loss,max_extra_mV=max(r['max_feed_A']*extra for r in rows),
                min_U4_V=min(values),within=sum(x>=13 for x in values)))
    # Give each rail one 25 mOhm additional series allocation. No shared loss credit.
    result=[]
    for added in (0,25,250,1500,2500):
        points=[(r['U4_V']-r['max_feed_A']*added/1000,
                 r['U5_V']-r['logic_A']*added/1000) for r in rows]
        result.append(dict(added_mohm=added,minimum_U4_V=min(x for x,y in points),
                       minimum_U5_V=min(y for x,y in points),
                       within=sum(x>=13 and y>=8 for x,y in points)))
    assert result[1]['within']==464 and result[-1]['within']<464
    return dict(old_sha256=sha(OLD),old_mohm=old,comparison=examples,added=result,
        cooling=data['selection']['cooling'],earlier_checks=data['selection']['count'],
        max_U4_A=max(r['max_feed_A'] for r in rows),max_U5_A=max(r['logic_A'] for r in rows),
        max_winding_A=max(r['row']['rms_A'] for r in data['cases']))


def collect(read):
    mode=[read('playing-'+s)['runs'][-1] for s in ('108','198','220','235.4','242')]
    windows=[v for m in mode for v in m['last_four_100ms']]
    last=[s for m in mode for s in m['steady_winding_sensor']['stress']]
    assert len(windows)==20
    startup=read('startup')['rows']
    wire=read('wire-screens')['ratings']
    s=dict(ht_winding_A=max(max(v['winding_rms_A'].values()) for v in windows),
       rect_rms_A=max(v['bank_and_pass']['cb506_rect']['rms'] for v in windows),
       rect_peak_A=max(v['bank_and_pass']['cb506_rect']['max'] for v in windows),
       bank_rms_A=max(v['bank_and_pass']['equal_56uF_each_A']['rms'] for v in windows),
       output_plate_max_V=max(s[k]['plate_V']['max'] for s in last for k in ('a','b')),
       start_winding_max_A=max(r['peak_winding_A'] for r in startup),
       start_cycle_A=max(r['max_cycle_winding_A'] for r in startup),
       start_bank_V=max(r['bank_peak_V'] for r in startup),
       start_cutoff_max_A=max(r['cutoff']['peak_abs_A'] for r in startup),
       start_pass_A=max(r['series_feed']['peak_abs_A'] for r in startup),
       red_V=wire['red_pair_RMS_V'],red_pk_V=wire['red_pair_peak_V'],
       wire_charge_max_A=wire['charge_peak_A'],wire_charge_I2t_A2s=wire['charge_heat_J']/.0013,
       speaker=wire['speaker_25W'],logic_pulse_A=read('damped')['summary']['limited']['pulse_A'],
       breaker_A=read('breaker')['bounds']['initial_A'],
       coil_pk_A=max(r['conductor_peak_A'] for r in read('k3-high')['samples']),
       drive_A=max(r['reversal_36V_A'] for r in read('tank')['stress']),
       heater_trial_max_A=max(r['winding_A'] for r in read('heater-edges')['cases']),
       heater_start_max_A=max(r['peak_A'] for r in read('heater-phase')['grid']),
       heater_start_i2t_A2s=max(r['i2t_100ms'] for r in read('heater-phase')['grid']))
    s['heater_weld_max_A']=max(r['peak_A'] for r in read('heater-inrush')['faults']
                                   if r['cap_uF']==47000 and r['state']=='weld')
    return s
