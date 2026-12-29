"""Compare the B1 C26 case screen with the signed pad results without equating them."""
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
WHOLE=HERE.parents[1]/'whole-amp'
LAYOUT=WHOLE/'revision-b-layout'
PROOF=LAYOUT/'direct-return/evidence/comparison.json'
SUPPLY=WHOLE/'revision-b/supply-start-review/evidence/results.json'
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current/model/board'
OUT=HERE.parent/'evidence/c26-screen.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def solve():
    issues=json.loads(SUPPLY.read_bytes())
    peak=issues['C26_peak_V']
    assert abs(peak-485.85)<.01
    results=json.loads(PROOF.read_bytes())
    rows=[]
    for tag,group in results['rows'].items():
        for name,ref in group.items():
            f=CACHE/name/f'case-{tag}.json'
            assert sha(f)==ref['case_hash'],str(f)
            data=json.loads(f.read_bytes())
            assert data['boards']['power']==ref['power_hash'] and not data['hardware_verified'] and not data['release']
            result=data['result']
            pad=result['land_C']['C26']['peak_C']
            rows.append(dict(case=tag,layout=name,sha256=ref['case_hash'],board=ref['power_hash'],
                        C26_pad_peak_C=pad,surface_rise_to_screen_K=100-pad))
    assert len(rows)==85
    worst={k:max((r for r in rows if r['layout']==k),key=lambda r:r['C26_pad_peak_C']) for k in group}
    return dict(sha256={p.name:sha(p) for p in (Path(__file__),PROOF,SUPPLY)},hot_peak_V=peak,
        case_limit_C=100,conditional_margin_V=510-peak,highest_pad_by_layout=worst,records=rows,
        status='These pad predictions and missing-load peaks are separate cases. No capacitor case surface result. No thermal or electrical release.',
        surface_C=None,hardware_verified=False,release=False)
if __name__=='__main__':
    assert __debug__
    r=solve()
    s=json.dumps(r,indent=1,allow_nan=False)+'\n'
    if '--check' in sys.argv:assert OUT.read_text()==s
    else:OUT.write_text(s)
    for k,v in r['highest_pad_by_layout'].items():print(k,v['C26_pad_peak_C'],v['case'])
