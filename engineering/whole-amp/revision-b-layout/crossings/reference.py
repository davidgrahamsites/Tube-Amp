"""Measure separation to possible ground transitions. Do not infer a return current."""
from math import dist

def inspect(board,via):
    options=[t for t in board.pads+board.vias if t.net=='GND' and t.layer=='*']
    def side(point):
        gap,ref,x,y=min((dist(point,x.core.centroid.coords[0]),x.name,*x.core.centroid.coords[0])for x in options)
        return dict(signal_mm=list(point),ground=ref,ground_mm=[round(x,6),round(y,6)],distance_mm=round(gap,6))
    current=[side(t.core.coords[0])for t in board.vias if t.net=='DB_CH']
    assert len(current)==2
    return dict(current=current,trial=side(via))
