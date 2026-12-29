from PIL import Image
import numpy as np,json,math
from pathlib import Path
src=Path('sources/pcb-lettering/GoodGaryAmps-approved-concept.png')
a=np.array(Image.open(src).convert('RGB')); m=a.min(2)>180
# Trace CAD polygon outlines from pixel-cell boundary, without altering reference.
edges={}
for y,x in zip(*np.where(m)):
 for ok,s,t in [(y==0 or not m[y-1,x],(x,y),(x+1,y)),(x==m.shape[1]-1 or not m[y,x+1],(x+1,y),(x+1,y+1)),(y==m.shape[0]-1 or not m[y+1,x],(x+1,y+1),(x,y+1)),(x==0 or not m[y,x-1],(x,y+1),(x,y))]:
  if ok:edges[s]=t
loops=[]
while edges:
 start=next(iter(edges));p=start;loop=[]
 while p in edges:
  loop.append(p);p=edges.pop(p)
  if p==start:break
 if len(loop)>100:loops.append(loop)
def area(q):return sum(x*v-u*y for (x,y),(u,v) in zip(q,q[1:]+q[:1]))/2
def rdp(q,e):
 if len(q)<3:return q
 a,b=np.array(q[0],float),np.array(q[-1],float);v=b-a
 d=np.linalg.norm(np.array(q)-a,axis=1) if np.linalg.norm(v)==0 else np.abs(np.cross(v,np.array(q)-a))/np.linalg.norm(v)
 i=int(np.argmax(d))
 return rdp(q[:i+1],e)[:-1]+rdp(q[i:],e) if d[i]>e else [q[0],q[-1]]
def simplify(q):
 i=max(range(len(q)),key=lambda i:sum((q[i][k]-q[0][k])**2 for k in [0,1]))
 pts=rdp(q[:i+1],3)[:-1]+rdp(q[i:]+q[:1],3)[:-1]
 # Fit each edge to nearest multiple of 45 degrees, intersect adjacent lines.
 lines=[]
 for a,b in zip(pts,pts[1:]+pts[:1]):
  dx,dy=b[0]-a[0],b[1]-a[1];ang=round(math.atan2(dy,dx)/(math.pi/4))*math.pi/4
  nx,ny=round(-math.sin(ang),8),round(math.cos(ang),8);c=nx*(a[0]+b[0])/2+ny*(a[1]+b[1])/2
  if lines and abs(lines[-1][0]*ny-lines[-1][1]*nx)<1e-6:continue
  lines.append((nx,ny,c))
 out=[]
 for (a,b,c),(d,e,f) in zip(lines[-1:]+lines[:-1],lines):
  det=a*e-b*d
  if abs(det)<1e-6:continue
  out.append(((c*e-b*f)/det,(a*f-c*d)/det))
 return out
loops=sorted(loops,key=lambda q:abs(area(q)),reverse=True)
loops=[simplify(q) for q in loops if abs(area(q))>100]
x0=min(x for q in loops for x,y in q);x1=max(x for q in loops for x,y in q);y0=min(y for q in loops for x,y in q)
s=55/(x1-x0);loops=[[[round((x-x0)*s,5),round((y-y0)*s,5)] for x,y in q] for q in loops]
h=max(y for q in loops for x,y in q)
out=Path('engineering/whole-amp/pcb-measured-r');(out/'lettering-geometry.json').write_text(json.dumps({'text':'GoodGaryAmps','reference':str(src),'width_mm':55,'height_mm':h,'view':'top','placement_mm':[50,3],'loops_mm':loops,'method':'Raster outline traced to polygons; edge lines fitted to multiples of 45 degrees. Editable CAD geometry, subject to visual comparison.'},indent=2)+'\n')
path=' '.join('M '+' L '.join(f'{x},{y}' for x,y in q)+' Z' for q in loops)
(out/'review/GoodGaryAmps-vector.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="55mm" height="{h}mm" viewBox="0 0 55 {h}"><path fill="#222" fill-rule="evenodd" d="{path}"/></svg>')
print('loops',len(loops),'vertices',list(map(len,loops)),'height',h)
