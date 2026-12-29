"""Bind the H check to its actual project, package assignment and rerun records."""
from pathlib import Path
import hashlib,sys,json
from views import render
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
H=HERE.parent/'feedback-layout'
R=HERE.parent/'feedback-recheck/evidence'
W=HERE.parents[1]
B=W/'revision-b'
A=W/'revision-b-layout/bias-transfer/evidence'
F=HERE.parent/'ac-loss/evidence/loss.json'
ROOT=W.parents[1]
OUT=E/'checks.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def verify():
    evidence=H/'evidence'
    seal=read(evidence/'seal.json')
    assert seal['hold'] and not seal['release'] and len(seal['files'])==30
    for base,label in ((H/'board','files'),(evidence,'evidence'),(H.parent,'inputs')):
        for name,code in seal[label].items():assert sha(base/name)==code,name
    comp=read(evidence/'identity.json')['components']
    old=read(H.parent/'revision-g/evidence/identity.json')['components']
    mods=read(E/'parts.json')
    assert mods['seal_sha256']==sha(evidence/'seal.json')
    assert set(comp)-set(old)=={'R219','R220','C148'} and len(mods['parts'])==3
    for part in mods['parts']:
        q=comp[part['ref']]
        assert q['fields']['Trial part']==part['mpn'] and q['fields']['China code']==part['LCSC']
        assert q['value']==part['value'] and q['footprint']==part['footprint']
        assert [q['pins'][k] for k in '12']==part['pads']
    for ref,orig in old.items():
        x=comp[ref]
        assert x['footprint']==orig['footprint'] and x['value']==orig['value']
        assert x['pins']==(dict(orig['pins'],**{'6':'FB'}) if ref=='U1' else orig['pins'])
    assert comp['U1']['pins']['7']=='EQMID'
    assert read(evidence/'electrical.json')['links']==608 and len(comp)==291
    assert (E/'route.svg').read_text()==render()
    assert read(E/'trace.json')['inputs']['T05_Return.kicad_pcb']==seal['files']['T05_Return.kicad_pcb']
    kicad=(E/'kicad.log').read_text()
    assert kicad.count('Found 0 violations')==2 and 'Found 0 unconnected items' in kicad
    assert 'Found 0 schematic parity issues' in kicad and 'windows_h.py 2448' in kicad
    assert '30 native files verified. 608 links' in kicad
    assert not read(evidence/'erc.json')['ignored_checks']
    drc=read(evidence/'drc.json')
    assert not any(drc[k] for k in ('violations','schematic_parity','ignored_checks','unconnected_items'))
    # Prove that the inherited low winding and L/C identities used in the calculation still apply.
    for k in ('L1','L2','C17','C18','U2','J3'):
        assert comp[k]==old[k]
    assert len(read(F)['rows'])==216
    b1=read(E/'supply.json')
    assert len(b1['comparisons'])==8
    for name,r in b1['comparisons'].items():
        assert r['same'] and r['same_deck'] and sha(B/'supply-start-review/evidence'/name)==r['sha256']
    d=read(E/'distortion.json')
    assert d['fresh_transients']==64 and d['matching_model_signatures']==64 and not d['different_transients']
    for name,h in d['replayed_sha256'].items():assert h==sha(B/'distortion-review/evidence'/name)
    assert len(read(A/'transfer.json')['meshes'])==6 and len(read(A/'capacitors.json')['estimate']['cases'])==19
    assert len(read(B/'plate-noise/evidence/noise.json')['rows'])==7
    summary={}
    for name,count in (('nominal',16),('corners',128),('matched',8),('noise',8)):
        data=read(R/(name+'.json'))
        assert not data['release'] and data['hold'] and len(data['rows'])==count
        if name in ('nominal','corners'):
            rows=data['rows']
            assert all(r['loop']['passed'] for r in rows)
            if name=='nominal':assert all(r['step']['passed'] for r in rows)
            summary[name]={k:min(r['loop']['minimum_phase_deg'] for r in rows if r['unit']==k) for k in 'AB'}
        if name=='matched':
            assert all(not t['G']['B']['passed'] and t['H_vs_G']['points']==301 for t in data['rows'])
            summary['max_change_dB']=max(t['H_vs_G']['peak_abs_dB'] for t in data['rows'])
        if name=='noise':
            summary['max_EQMID_25C_nVrms']=max(r['total_nVrms']['EQMID'] for t in data['rows'] for r in t['results'] if r['resistor_C']==25)
    paths=[Path(__file__),HERE/'route_check.py',HERE/'views.py',evidence/'seal.json',evidence/'feedback.json',F,
           B/'plate-noise/evidence/noise.json',A/'transfer.json',A/'capacitors.json',
           B/'supply-start-review/evidence/results.json',B/'distortion-review/evidence/results.json',
           W.parent/'circuit-workflow/evidence/c26-screen.json']
    paths+=[E/f for f in ['trace.json','supply.json','distortion.json','parts.json','kicad.log','route.svg']]
    paths+=[R/(key+'.json') for key in ('nominal','corners','matched','noise')]
    return dict(task='FB-464',board=seal['revision'],board_sha256=seal['files']['T05_Return.kicad_pcb'],
        inputs={str(p.relative_to(ROOT)):sha(p) for p in paths},summary=summary,
        checks=dict(native_pins=799,links=608,apertures=2448,assigned=3,original_positions=288,
        noise_B1=7,ground_mesh_receipts=6,ground_profiles=19,supply_B1=8,distortion_B1=64,
        idle_filter_controls=216,H_loops_and_steps=16,H_tolerance_loops=128,H_resistor_noise=8),
        limits='Separate simulations. No assembled H or combined system measurement. Ground comparisons use saved copper solves.',
        release=False,hardware_verified=False,order=False)
if __name__=='__main__':
    assert __debug__
    result=verify()
    if '--check' in sys.argv:assert result==read(OUT)
    else:OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('verify.py',result['summary'],result['checks'])
