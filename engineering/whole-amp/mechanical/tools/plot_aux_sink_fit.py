"""Show the proposed rear mounting window and the normal direction to the power board."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from aux_sink_fit import REVIEW


def draw():
    data=json.loads((REVIEW/'aux-sink-fit.json').read_text())
    r=next(row for row in data['results'] if row['outer_depth_mm']==130 and row['U4_sink']=='SK 624 75 SA')
    width=r['usable_face_width_mm']
    height=data['tray_height_mm']-2*data['wall_mm']
    fig,(ax,depth)=plt.subplots(2,1,figsize=(8.3,5.7),height_ratios=(2.1,1),layout='constrained')
    ink,blue,green='#203b4a','#377898','#3b7b69'
    ax.add_patch(Rectangle((0,0),width,height,facecolor='#edf1ef',edgecolor=ink))
    gutter=r['face_width_remaining_mm']/3
    left=gutter
    for name,colour,label in [(r['U4_sink'],blue,'U4'),(r['other_sink'],green,'U5 / U6 / U7')]:
        w,h,_=data['profiles_width_height_depth_mm'][name]
        ax.add_patch(Rectangle((left,(height-h)/2),w,h,facecolor=colour))
        ax.text(left+w/2,height/2,f'{label}\n{name}\n{w:g} × {h:g} mm',ha='center',va='center',color='white')
        left+=w+gutter
    ax.set(xlim=(-1,width+1),ylim=(-1,height+1),aspect='equal',xlabel='Distance from right edge of PA recess (mm)',ylabel='Height (mm)')
    ax.set_title('Rear face of the proposed tray · 157.3 × 81 mm window',loc='left',fontsize=12)
    ax.spines[['top','right']].set_visible(False)
    start=100
    for w,c,label in [(r['U4_body_gap_mm'],'#e7efec','Gap'),(4.572,'#c68951','U4'),(1.5,'#d6bd8e',''),(17,blue,'SK 624')]:
        depth.add_patch(Rectangle((start,0),w,1,facecolor=c,edgecolor='white'))
        if label:depth.text(start+w/2,.5,label,ha='center',va='center',color='white' if c==blue else ink)
        start+=w
    depth.axvline(100,color=ink);depth.axvline(128,color=ink)
    depth.set(xlim=(99,129),ylim=(-.12,1.12),yticks=[],xlabel='Tray depth coordinate (mm), front to rear')
    depth.set_title('U4 section · 4.928 mm left for all other projections and clearance',loc='left',fontsize=12)
    depth.spines[['top','left','right']].set_visible(False)
    fig.savefig(REVIEW/'aux-sink-fit.png',dpi=155)
    plt.close(fig)


if __name__=='__main__':
    draw()
