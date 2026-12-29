"""Check the actual refilled inner planes and capture a compact non-native receipt."""
from bank import *
from shapely import union_all,Point,box,LineString
from collections import Counter
import ground,opens,json
sys.path.insert(0,str(L/'clearance/factory'))
from hv_inventory import groups,adjacent
from mesh import digest as fingerprint


def inspect(a,b):
    prior=verify()['copper']
    out=Path(b.source).parent.parent
    assert out.resolve().is_relative_to(CACHE)
    drc=read(out/'bank-drc.json')
    nets=fingerprint(b)
    before=fingerprint(a)
    assert before['B_RAW']==prior['identity']['changed_hashes']['B_RAW'][-1]
    assert all(nets[n]==prior['identity']['changed_hashes'][n][-1] for n in ['GND','B_SCREEN'])
    assert a.edge==b.edge and a.stackup==b.stackup and a.vias==b.vias and a.footprints==b.footprints
    def traces(board):return Counter(overlay.key((t.net,t.layer,t.width,t.start,t.end))for t in board.tracks)
    x,y=traces(a),traces(b)
    assert x-y==Counter([overlay.key(OLD)])and y-x==Counter(map(overlay.key,added()))
    hv=adjacent(b,groups(b))
    returns=ground.check(b)
    summary=dict(native=digest(out/PCB),earlier=REFERENCE,prior_raw=before['B_RAW'],
        raw=nets['B_RAW'],GND=nets['GND'],screen=nets['B_SCREEN'],
        track_counts=[len(a.tracks),len(b.tracks)],new_segments=list(added()),removed=OLD,
        hv_pairs=len(hv),raw_pairs=[q for q in hv if 'B_RAW'in q['upper']+q['lower']],
        GND_local=returns,foil_mm=b.stackup.layer('In3.Cu').thickness_mm,
        all_other_tracks_unchanged=True,pads_unchanged=True,outline_unchanged=True,vias_unchanged=True,
        schematic_inputs_unchanged=True,source_hashes={f:digest(HERE/f) for f in ('bank.py','bank_trial.py','return_check.py','ground.py','precheck.py')},release=False,operation_authorized=False,hardware_verified=False,exit_code=0)
    assert all(digest(out/name)==h for name,h in guard()['candidate'].items()if name!=str(PCB))
    for file,record in [('drc',drc),('native',summary)]:
        (E/(file+'.json')).write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print('returns',returns)
    print('adjacent',len(hv),summary['raw_pairs'])
