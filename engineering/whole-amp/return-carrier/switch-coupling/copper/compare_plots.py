"""Read back the independently plotted KiCad Gerber and match the six repaired islands."""
from pathlib import Path
import json,sys,shapely
from shapely import affinity
from hertzon.pcbimport import board as B

base=Path('generated')
for record in sorted(base.glob('*-In?.json')):
    info=json.loads(record.read_text())
    key=record.stem
    original,prepared,final=[shapely.from_wkb((base/(key+'-'+stage+'.wkb')).read_bytes()) for stage in ['raw','prep','fixed']]
    ox,oy=info['origin_m']
    image=B.G.read_file(base/(key+'_Cu.gbr'),arcs=True)
    islands=image.polygons()
    point=affinity.translate(original.representative_point(),ox,oy)
    k,=(p for p in islands if p.contains(point))
    plotted=affinity.translate(k,-ox,-oy)
    print(key,'gbr issues',[str(m)[:90] for m in image.messages[:2]],'counts',len(islands),info['pieces'],'holes',len(plotted.interiors),info['holes'],'area',plotted.area*1e6,info['raw_mm2'],flush=True)
    plot_xor=plotted.symmetric_difference(original)
    result=dict(gerber_messages=[str(m) for m in image.messages],gerber_holes=len(plotted.interiors),gerber_islands=len(islands),
        gerber_mm2=plotted.area*1e6,gerber_reader_xor_mm2=plot_xor.area*1e6,
        gerber_normalized_xor_mm2=plotted.symmetric_difference(final).area*1e6,
        gerber_normalized_xor_ppm=plotted.symmetric_difference(final).area/plotted.area*1e6)
    assert len(plotted.interiors) == len(original.interiors) and len(islands) == info["pieces"][0]
    result["gerber_reader_1nm_xor_mm2"]=shapely.symmetric_difference(plotted,original,grid_size=1e-9).area*1e6
    print(key,result,flush=True)
    (base/(key+'-plotted.wkb')).write_bytes(plotted.wkb)
    (base/(key+'-plot.json')).write_text(json.dumps(result,indent=2)+'\n')
