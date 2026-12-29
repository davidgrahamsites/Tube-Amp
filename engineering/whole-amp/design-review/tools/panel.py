"""Compare control locations with the proposed panel harness and the new command input."""
from hashlib import sha256
from itertools import combinations
from math import dist
import csv
import json

from native_checks import WHOLE, OUT

H = WHOLE / 'harness-integration/results'
FILES = [WHOLE/'mechanical/fit-register.json', WHOLE.parent/'panel-harness/harness-schedule.csv',
         WHOLE/'expression-control/results/panel-wet-calibration.json',
         WHOLE/'control-switching/results/debounce-input/checks.json', H/'pot-connectors.csv',
         H/'cable-loading.json', H/'clean-tone-block-fault.json', H/'clean-tone-feed.json']


def main():
    panel=json.loads(FILES[0].read_text())["control_panel_study"]
    with FILES[1].open() as source:
        harness={row['pot']:row for row in csv.DictReader(source)}
    locations={row['reference']:row for row in panel['controls']}
    assert len(locations) == 10 and locations.keys()==harness.keys()
    assert all(row['pot_candidate_mpn']==harness[key]['pot_candidate_mpn'] for key,row in locations.items())
    width,depth=panel['screen_frame_mm']
    size=panel['knob_swept_diameter_mm']
    def xy(key):
        return locations[key]['xy_mm']
    def edge(position):
        x,y=position
        return min(x,width-x,y,depth-y)-size/2
    gaps=[(dist(xy(a),xy(b))-size,a,b) for a,b in combinations(locations,2)]
    original=harness['RV602']
    links=[original['proposed_cavity'+str(i)] for i in range(1,4)]
    assert links==['WET_TOP','WET_W','GND']
    assert 'A100K' in original['pot_candidate_mpn']
    debounce=json.loads(FILES[3].read_text())
    with FILES[4].open() as source:
        cavities=list(csv.DictReader(source))
    assert len(cavities)==30
    conflicts=[row for row in cavities if row['net']!=harness[row['pot']]['proposed_cavity'+row['cavity']]]
    loading, fault, tone = [json.loads(f.read_text()) for f in FILES[5:]]
    exceeded=sum(r['worst_abs_delta_100_to_20000_db'] > loading['comparison_budget_db']
                 for r in loading['loaded_cases'])
    missed=[r for r in loading['loaded_cases'] if r['within_1db_at_10k_and_20k']
            and not r['within_1db_over_100_to_20000']]
    points=sum(any(abs(r['delta_db'][hz])>loading['comparison_budget_db'] for hz in ('10000','20000'))
               for r in loading['loaded_cases'])
    assert points==loading['exceeding_budget_count']
    assert exceeded==sum(not r['within_1db_over_100_to_20000'] for r in loading['loaded_cases'])
    assert len(missed)==exceeded-points
    original_case, modified_case = fault['cold_C2_already_shorted']['nominal']
    assert not original_case['common_block_fitted'] and modified_case['common_block_fitted']
    result=dict(hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in FILES},
                proposal_count=len(locations),lengths_unset=sum(a['length_mm']=='TBD' for a in harness.values()),
                screen_mm=[width,depth],knob_sweep_mm=size,closest_edge_mm=min(edge(xy(r)) for r in locations),
                closest_knob_gap_mm=min(gaps)[0],nearest_pairs=[[a,b] for gap,a,b in gaps if gap < min(gaps)[0]+1e-6],
                old_RV602=original['pot_candidate_mpn'],old_cavities=links,
                panel_position_mm=xy('RV602'),debounce_old_cases=debounce['timing_cases'],
                debounce_max_added_s=debounce['maximum_added_timing_change_s'],
                old_cavity_count=len(cavities),old_cavity_conflicts=conflicts,
                cable_cases=len(loading['loaded_cases']),cable_exceeded_1dB_full_band=exceeded,
                cable_exceeded_1dB_10k_20k=points,missed_by_two_points=missed,
                C2_short_original_steady_V=original_case['steady_V']['top'],
                C2_short_new_steady_V=modified_case['steady_V']['top'],
                C2_short_new_start_peak=modified_case['panel_max_in_12s']['top'],
                largest_tone_change_dB=tone['largest_sample_change_dB'],
                limits="Older 100 kΩ panel schedule and opening rectangle only. Use the later 10 kΩ linear panel command for the expression option. No finger, lug, sleeve, bushing or installed fit approval. Historical debounce delay is a change on the earlier board, not total switching time.")
    (OUT/'panel.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(conflicts,exceeded,result['closest_edge_mm'],result['closest_knob_gap_mm'],result['lengths_unset'],result['old_cavities'])


if __name__=='__main__':
    main()
