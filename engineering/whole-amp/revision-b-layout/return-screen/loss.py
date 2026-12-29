"""Locate ground constrictions within the existing 0.075 mm full-sheet DC solves."""
from math import isclose
from sheet import L, E, read, digest, version
import sys,json

def totals(k,data):
    b,h=read(k)
    source=L/f'installed-heat/evidence/{k}-ground.json'
    stored=json.loads(source.read_bytes())
    assert stored['pcb_hash']==data['hash']==h and stored['revision']==version()
    q=stored['group']
    assert q['full_plane']and q['net']=='GND' and q['residual']<1e-6
    assert isclose(q['grid_mm'],.075)and isclose(q['calculation_A'],.01)
    shown=sum(v[-1] for v in q['tile_W'])+q['hole_W']
    assert abs(q['watts']-shown-q['watts']*q['omitted_fraction'])<q['watts']*1e-8
    assert isclose(q['watts'],q['calculation_A']**2*q['mohm']*.001,rel_tol=1e-8)
    def summarize(windows):
        # Include each half-mm tile that touches any expanded window, on every layer.
        # Also take every hole in the XY windows and charge all discarded power here.
        def near(x,y,margin):
            return any(x>=a-margin and x<=c+margin and y>=b-margin and y<=d+margin
                       for a,b,c,d in windows)
        foil=sum(w for j,x,y,w in q['tile_W']if near((x+.5)*.5,(y+.5)*.5,.25))
        barrel=sum(w for j,x,y,w in q['hole_W_by_layer']if near(x,y,0))
        return dict(gross_area_windows=len(windows),foil=foil,barrel=barrel,
            upper_fraction=(foil+barrel)/q['watts']+q['omitted_fraction'])
    small=[w for p in data['contacts']['layers'].values()for w in p['restrictions']['0.5']]
    boxes=[(x-2,y-2,X+2,Y+2)for x,y,X,Y in [a['box']for a in small]]
    return dict(source=digest(source),pins=[q['source'],q['sink']],grid_mm=q['grid_mm'],
                watts=q['watts'],current_A=q['calculation_A'],mohm=q['mohm'],
                omitted=q['omitted_fraction'],windows=summarize(boxes),regions=boxes)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Use ordinary Python with all checks enabled')
    data=json.loads((E/'screen.json').read_text())['boards']
    result={k:totals(k,data[k])for k in ('main','power')}
    target=E/'loss.json'
    text=json.dumps(result,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:target.write_text(text)
    assert text==target.read_text()
    for k,r in result.items():print(k,r['pins'],r['windows'])
