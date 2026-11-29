"""Test maximum snap-in can bodies against the present Power and Control placement.

Since CB-139 the two 1000u placeholders are gone from the active board. Their record comes from the source board.
The CB-139 and CB-142 receipts are history. This run writes the CB-144 trial receipt.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pcbnew as k
from place import BASE,RESERVES,SIZES
from check_u5_sink import box

MODULE=Path(__file__).resolve().parents[1]
SOURCE=MODULE/'boards/Renegade_PowerControl.kicad_pcb'

def run():
    board=k.LoadBoard(str(SOURCE))
    w,h=SIZES['PowerControl']
    xs,ys=np.meshgrid(np.arange(0,w+.1,.5),np.arange(0,h+.1,.5))
    # Nichicon sleeve maximum diameter is D+1.5. No extra assembly gap credited.
    radius=18.25
    free=(xs>=radius)&(ys>=radius)&(xs<=w-radius)&(ys<=h-radius)
    old={}
    obstacles={}
    for f in k.LoadBoard(str(BASE/'Renegade_Control.kicad_pcb')).GetFootprints():
        if f.GetReference() in ('C201','C208'):
            old[f.GetReference()]=dict(value=f.GetValue(),footprint=f.GetFPIDAsString(),
                                       pins={p.GetNumber():p.GetNetname() for p in f.Pads()})
    for f in board.GetFootprints():
        ref=f.GetReference()
        assert ref not in old,ref
        courtyard=f.GetCourtyard(k.F_CrtYd)
        area=courtyard.BBox() if courtyard.OutlineCount() else f.GetBoundingBox(False,False)
        obstacles[ref]=box(area)
    for x,y,dx,dy,label in RESERVES['PowerControl']:
        obstacles[label]=[x,y,x+dx,y+dy]
    overlaps=np.zeros(xs.shape,dtype=int)
    for left,top,right,bottom in obstacles.values():
        dx=np.maximum(0,np.maximum(left-xs,xs-right))
        dy=np.maximum(0,np.maximum(top-ys,ys-bottom))
        overlaps+=dx*dx+dy*dy<radius**2
    assert set(old)=={'C201','C208'} and all(c['value']=='1000u' for c in old.values())
    minimum=int(np.min(overlaps[free]))
    return dict(checkpoint='CB-147' if board.FindFootprintByReference('JC021') else 'CB-144',board_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                part='LGU1V223MELC',required_count=4,required_bank_uF_per_rail=44000,
                body_nominal_diameter_height_mm=[35,50],screen_diameter_mm=2*radius,
                grid_mm=.5,source_legacy=old,empty_centers=int(np.sum(free&(overlaps==0))),
                minimum_other_envelopes_overlapped=minimum,
                limitations='One maximum circular body at a time. Candidate centers on the top face. Both legacy cans are removed and the five bank tabs are obstacles. Uses XY courtyards and hard reserves only. No copper, drill, vent or assembly margins credited. No conclusion about the opposite face, repacking or cabinet mounting.')

if __name__=='__main__':
    receipt=run()
    prefix = 'keyed' if receipt['checkpoint']=='CB-147' else 'trench'
    (MODULE/f'review/{prefix}-bank-reservoir-space.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(receipt['empty_centers'],receipt['minimum_other_envelopes_overlapped'])
