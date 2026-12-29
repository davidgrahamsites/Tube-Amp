"""Right-handed local millimeter geometry shared by chassis part generators."""
import math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'geometry'))
from solids import Package,PALETTE,bounds,V,X,Y,Z,box,post,bar,Part,joined,lead
PALETTE.update(anodized='cc8140',enamel='1c2735',frame='464d57',bell='293443',strap='767f87',oxide='295861',
          copper='ba6935',phenolic='65392b',glass='a3ddee',getter='737e90',
          wind='d8863f',saddle='d5dcde',brass='d3a35e',silicone='b6b4af',alloy='9da8ae',
          red='b84936',wax='b16439',liner='3d4547',fiber='ce9c6e',sleeve='273751',mark='eeeeed')
def ring(x,y,z,od,bore,h):
    return post(x,y,z,od,h).cut(post(x,y,z-.1,bore,h+.2))
def capsule(x,y,z,w,d,h):
    if d<w:
        s= capsule(0,0,z,d,w,h)
        s.rotate(V(),Z,90)
        s.translate(V(x,y,0))
        return s
    if d-w<1e-5:return post(x,y,z,w,h)
    return joined(box(x,y,z,w,d-w,h),*[post(x,y+i*(d-w)/2,z,w,h)for i in (-1,1)])
def roundxy(x,y,z,w,d,h,r):
    a=box(x,y,z,w,d,h)
    edges=[e for e in a.Edges if e.BoundBox.ZLength>h-.0001]
    return a.makeFillet(min(r,min(w,d)/2-.001),edges)
def fastener(x,y,z,d,h):
    a=post(x,y,z,d,h)
    return a.cut(box(x,y,z+h*.55,d*.81,d*.15,h)).cut(box(x,y,z+h*.55,d*.15,d*.81,h))
def turn(s,deg):
    s.rotate(V(),Z,deg)
    return s
def cart(r,deg):
    t=math.radians(deg)
    return r*math.cos(t),r*math.sin(t)
def radial(s,r,deg,z=0):
    s.translate(V(r,0,z))
    return turn(s,deg)
def spindle(x,y,z,d,h,rounding):
    a=post(x,y,z,d,h)
    edges=[e for e in a.Edges if e.BoundBox.ZMin>z+h-.0001 or e.BoundBox.ZMax<z+.0001]
    return a.makeFillet(rounding,edges)
def body(spec):
    return Package(dict(pins=[('0',0,0)],example={},spec=dict(x=0,y=0,z=0,style=spec['style'],stand=0,lead=.7,pitch=0)))
