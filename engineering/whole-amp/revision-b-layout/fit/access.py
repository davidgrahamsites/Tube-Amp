"""Test the J1109 plug withdrawal envelope against the saved front-side footprint boxes."""
from pathlib import Path
import sys
from shapely import box
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import E,read,sha,dump,pcb


def run():
    g=read(E/'power-geometry.json')
    f=read(E/'fit.json')
    assert g['pcb_hash']==f['boards']['power']['pcb_hash']==sha(pcb('power'))
    v=g['parts']
    region=box(*v['J1109']['box'])
    left,bottom,right,top=region.bounds
    mount=(left+right)/2
    height=(top+bottom)/2
    # Both orientations use the same transverse center. This is a swept outline check only.
    header=[32.9,21.56,23.6]
    plug=[50.5,21.52,28.95]
    extra=plug[0]-header[0]
    assert extra>0
    sets={}
    for name,direction in [('left',-1),('right',1)]:
        start=mount+.5*direction*header[0]
        def obstacles(extension):
            x=start+extension*direction
            r=box(min(start,x),height-plug[1]/2,max(start,x),height+plug[1]/2)
            return [(k,round(r.intersection(box(*row['box'])).area,5)) for k,row in v.items()
                if k!='J1109' and r.intersection(box(*row['box'])).area>1.e-6]
        short=obstacles(extra)
        full=obstacles(plug[0])
        assert short and full
        def gap(k):
            x1,_,x2,_=v[k]['box']
            return (x1-right if direction>0 else left-x2)
        key=min((k for k,area in full),key=gap)
        sets[name]=dict(near=key,courtyard_distance_mm=round(gap(key),4),
            centered_distance_mm=round(gap(key)+.5*(right-left-header[0]),4),
            overlap_at_minimum_mm2=short,withdrawal_mm2=full)
    clearance=f['z']['keep_free_above_power_mm']
    alternative=dict(header='1392186',mate='1391645',pitch_mm=15.24,pins_each=3,width_mm=38.96,
        body_height_mm=29.25,plug_length_mm=35.25,
        required_overlap_without_lead_bend_mm=29.25+35.25-clearance,
        width_over_current_box_mm=38.96-(right-left),direct_substitution=False)
    assert sets['left']['near']=='D5' and sets['right']['near']=='J1103'
    data=dict(header='1716846',plug='1149095',header_mm=header,plug_mm=plug,minimum_extension_mm=extra,
        layout_hash=g['pcb_hash'],reader_hash=sha(Path(__file__)),vertical_candidate=alternative,
        origin_mm=[mount,height],test=sets,hardware_verified=False,release=False,
        basis='Centered bounding volumes. A shared plan region requires the installed height and tool path. No housing interference is inferred at a different elevation.')
    dump(E/'j1109-access.json',data)
    print('J1109',sets,alternative,flush=True)


if __name__=='__main__':run()
