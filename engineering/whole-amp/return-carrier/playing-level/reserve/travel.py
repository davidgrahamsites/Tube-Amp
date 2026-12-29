"""Check cold gain travel, land patterns and thermal drift for the fit options."""
from pathlib import Path
import json,sys,csv,math,re,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B1=ROOT/'revision-b-layout/cad/main/Main_B.kicad_pcb'
RANGE=ROOT/'revision-b/evidence/wiper-range.json'
COLD=RANGE.with_name('return.json')
PAIRS=ROOT.parent/'scope-link/evidence/2026-12-27-mable/matched-input/matched.csv'
OPTIONS=HERE/'options.csv'
def check():
    w=json.loads(RANGE.read_text())
    parts={}
    board=B1.read_text()
    with OPTIONS.open() as f:
        for row in csv.DictReader(f):
            ref=row['reference']
            block,=[s for s in board.split('(footprint ')[1:] if f'(property "Reference" "{ref}"' in s]
            assert block.split('"')[1]==row['footprint']
            pads=block.split('(pad "')[1:]
            assert len(pads)==2
            for sign,pad in zip((-1,1),pads):
                assert f'(at {sign*.825} 0' in pad and '(size 0.8 0.95)' in pad
            base=re.search(r'\(property "Value" "([0-9.]+)k"',block)
            assert 1000*float(base[1])==int(row['baseline_ohm'])
            assert row['maximum_ppm_K']=='10' and row['tolerance_percent']=='0.1'
            assert row['disposition']=='MODEL_ONLY'
            parts.setdefault(ref,[]).append(row)
    rf=[int(parts[key][0]['trial_ohm'])for key in ('R910','R911')]
    assert sum(rf)==w['feedback_ohm']==38200
    assert [int(r['trial_ohm'])for r in parts['R909']]==[5760,6040,6190]
    # Apply the full 15 V to the series chain. Ignore RV901 to bound current.
    current=15/((5760+sum(rf))*.9975)
    for choices in parts.values():
        for r in choices:
            r['rail_power_bound_mW']=int(r['trial_ohm'])*1.0025*current**2*1000
            assert r['rail_power_bound_mW']<float(r['listed_mW'])
    original=json.loads(COLD.read_text())
    cold,=[x for x in original['travel'] if x['fixed']==5760]
    assert hashlib.sha256(COLD.read_bytes()).hexdigest()==w['inputs']['return.json']
    # Separate lower turns sensitivity. Replace the extra 5% case, never stack it.
    scale=cold['ends'][0]['scale']*14.624/math.sqrt(250)
    required=38200*(1-.0025)/(w['cold']['nominal_gain']/scale-1)
    assert 6197.25<required<6197.26
    # The bench gain is a transfer under load, never a winding ratio.
    with PAIRS.open() as f:records=list(csv.DictReader(f))
    assert len(records)==35 and len({q['step'] for q in records})==35
    for q in records:
        assert math.isclose(float(q['vout_rms'])/float(q['vin_rms']),float(q['gain']),rel_tol=1e-10)
    final,=[q for q in records if q['step']=='1000-6']
    bench_gain=float(final['gain'])
    # Use the nominal gain of the 20 pF loose fixture.
    import importlib.util
    src=HERE/'winding/loose.py'
    spec=importlib.util.spec_from_file_location('loose',src)
    loose=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loose)
    base=loose.pair(math.sqrt(250),1000)['gain']
    gain_scale=cold['ends'][0]['scale']*bench_gain/base
    stress=38200*(1-.0025)/(w['cold']['nominal_gain']/gain_scale-1)
    assert 6129<stress<6131
    result=[]
    for fixed in (5760,6040,6190,6800):
        end=w['reserved_at_each_end_ohm']
        err=w['combined_fixed_tolerance']
        low=fixed*(1+err)+end
        high=fixed*(1-err)+5000*w['guaranteed_fraction']-end
        gaps={k:[v['bounds_ohm'][0]-low,high-v['bounds_ohm'][1]] for k,v in w['cold']['spans'].items()}
        if fixed==5760:
            for k,m in gaps.items():
                assert all(abs(a-b)<1e-8 for a,b in zip(m,w['cold']['spans'][k]['original']['reserve_ohm']))
        result.append(dict(fixed_ohm=fixed,available_ohm=[low,high],gaps_ohm=gaps,
                          measured_transfer_sensitivity_ohm=stress-low,ratio_trial_lower_gap_ohm=required-low,ratio_trial_accepted=required>=low,original_range_accepted=all(min(v)>0 for v in gaps.values()),thermal_saving_ohm=(fixed-5760)*(.006-.0006)))
    assert [r['original_range_accepted']for r in result]==[True,True,True,False]
    assert [row['ratio_trial_lower_gap_ohm']>0 for row in result]==[True,True,False,False]
    assert [r['measured_transfer_sensitivity_ohm']>0 for r in result]==[True,False,False,False]
    return dict(matched_gain=bench_gain,nominal_loaded_gain=base,transfer_required_ohm=stress,files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [B1,RANGE,OPTIONS,COLD,PAIRS,src]},
        B1_pad_mm=[.8,.95],pitch_mm=1.65,gap_mm=.85,ratio_lower_scale=scale,ratio_required_ohm=required,parts=parts,legs=result,current_bound_A=current,release=False,hardware_verified=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    result=check()
    f=HERE/'evidence/travel.json'
    if sys.argv[1]=='--save':f.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert json.loads(f.read_text())==result
    print(result['legs'],result['current_bound_A'])
