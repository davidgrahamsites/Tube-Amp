"""Read the film board with KiCad Python and verify each moved site by rigid rotation."""
from math import radians,cos,sin
from unittest.mock import patch
from film_source import *
import native_readback as native


class Previous:
    def __truediv__(self,name):
        return PARENT/{'power-geometry.json':'revised-geometry.json','power-audit.json':'revised-power.json'}[name]


def transform(tag,doc,original):
    notes=read(PINS)
    moves={}
    count=0
    for name,record in notes['moves'].items():
        part=original[name]
        x,y,a=part['origin']
        assert (x,y)==tuple(record['from'][:2])and (a-record['from'][2])%360==0
        u,v,t=moves[name]=record['to']
        assert (t-a)%90==0
        rad=radians(a-t)
        for pad in part['pads']:
            dx=pad[2]-x
            dy=pad[3]-y
            pad[2]=round(u+dx*cos(rad)-dy*sin(rad),6)
            pad[3]=round(v+dx*sin(rad)+dy*cos(rad),6)
            if (t-a)%180:
                pad[4:6]=pad[4:6][::-1]
                pad[7:9]=pad[7:9][::-1]
            count+=bool(pad[0])
    assert len(moves)==notes['moved_footprints']and count==notes['moved_lands']
    return moves


def verify():
    pins,doc=inspect()
    reference=read(PARENT/'revised-power.json')
    spec=(215,574,546,24,pins['tracks'][1],pins['vias'][1],5,8)
    signed=dict(boards={'power':doc['readback']})
    with patch.multiple(native,COUNT={'power':spec},MATED=ROOT,SIGNED=PROJECT,
            SOURCE={'power':Previous()},POWER=OLD,AUDIT=PINS,assignments=transform):
        data=native.inspect('power',signed)
    row=data['power-audit']
    positions=data['power-geometry']
    row['inputs'].update({str(f.relative_to(L)):sha(f)for f in [Path(__file__),HERE/'film_source.py']})
    # Only the closed outside contour comes from the preceding drawing.
    # Load the changed internal contours from the copper file at every grid size.
    positions.update(contours_from=str(TARGET.relative_to(L)),internal_cuts=pins['inner_cuts'][1])
    assert positions['outline']==read(PARENT/'revised-geometry.json')['outline']
    assert row['explicit_no_connect']==reference['explicit_no_connect']
    assert positions['pcb_hash']==row['pcb_hash']==pins['candidate']
    assert len(positions['parts'])==215
    return {GEOMETRY:positions,AUDIT:row}


if __name__=='__main__':
    assert __debug__
    for path,doc in verify().items():
        publish(path,doc,'--check' in sys.argv)
    print('film_readback.py',sha(TARGET),len(read(AUDIT)['revised_positions']))
