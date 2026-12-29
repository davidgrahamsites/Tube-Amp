"""Locate inspection points from the checked curves. The viewer never sets a limit."""
import numpy as np
from walls import objects
from sleeves import space
from surfaces import E
from routes import read
from sources import digest


def places(cfg,p,term,rows):
    prior=read(E/'verification.json')
    assert prior['sources']['bands.json']==digest(E/'bands.json')
    parts=list(objects(cfg,p,term))
    by_name={r['key']:r for r in rows}
    def closest(key,body):
        row=by_name[key]
        c=row['c']
        center=(c[:,0]+c[:,3])*.5
        d=np.minimum.reduce([space(b,rho,center,c)for k,b,rho in parts if k==body])
        target=read(E/'routes.json')['flexible'][key]
        assert body==target['near'] and abs(float(d.min())-row['r']-target['min_mm'])<1.e-6
        return center[d.argmin()].round(5).tolist()
    gap=prior['worst_wrap']
    assert gap['path']=='outA' and gap['body']=='wall'
    marks=read(E/'bands.json')['full']['routes']['outA']['stations_mm']
    at=min(marks,key=lambda s:s[1])
    assert abs(at[1]-by_name['outA']['r']-.16-gap['clearance_mm'])<.002
    return dict(speaker=closest('monitorA','speaker'),pilot=closest('pilotB','S51'),
                baffle=at,wrap_mm=gap['clearance_mm'])
