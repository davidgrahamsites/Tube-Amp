"""Clear four mated latches on the Main access drawing. Keep all contacts and layers."""
from forward import *
MOVE={'J1011':(1.5,0.),'J1012':(11.,0.),'J1016':(-9.,0.),'J1017':(6.1,4.15)}
PATHS=[
 ('CL_TREBLE_TOP','In2',[(24.45,8.55),(25.65,7.35),(32,7.35)],[(25.95,8.55),(27.15,7.35),(32,7.35)]),
 ('CL_TREBLE_W','F',[(50.25,3.45),(32.549999,3.45),(27.45,8.55)],[(50.25,3.45),(34.05,3.45),(28.95,8.55)]),
 ('CL_BASS_TOP','F',[(24.45,11.55),(25.65,10.35),(27.45,10.35),(32.85,4.95),(40.05,4.95)],
  [(25.95,11.55),(27.15,10.35),(28.95,10.35),(34.35,4.95),(40.05,4.95)]),
 ('CL_BASS_TOP','F',[(56.55,8.55),(53.55,8.55)],[(67.55,8.55),(64.55,8.55),(53.55,8.55)]),
 ('CL_BASS_BOTTOM','F',[(57.15,17.25),(56.25,17.25),(53.55,14.55),(53.55,11.55)],[(57.15,17.25),(58.85,17.25),(64.55,11.55)]),
 ('CL_BASS_BOTTOM','In3',[(53.55,11.55),(49.2,7.2),(43.4,7.2)],[(64.55,11.55),(60.2,7.2),(43.4,7.2)]),
 ('DR_BASS_TOP','F',[(178.35,8.55),(198.45,8.55),(201.45,8.55)],[(178.35,8.55),(189.45,8.55),(192.45,8.55)]),
 ('DR_BASS_TOP','In2',[(201.45,8.55),(202.8,9.9),(202.8,15)],[(192.45,8.55),(193.8,9.9),(202.8,9.9),(202.8,15)]),
 ('DR_BASS_BOTTOM','F',[(209,9.9),(200.1,9.9),(198.45,11.55)],[(209,9.9),(191.1,9.9),(189.45,11.55)]),
 ('DR_BASS_BOTTOM','F',[(222.45,8.55),(220.5,8.55),(210.35,8.55)],[(228.55,12.7),(224.4,8.55),(210.35,8.55)]),
 ('DR_BASS_BOTTOM','In2',[(198.45,11.55),(198.45,14.55),(195.15,17.85),(195.15,27)],[(189.45,11.55),(195.15,17.25),(195.15,27)]),
 ('DR_TREBLE_W','B',[(254.7,3),(200.4,3),(194.85,8.55),(176.55,8.55)],
  [(254.7,3),(192,3),(189.3,5.7),(182.4,5.7),(179.55,8.55),(176.55,8.55)]),
 ('GND','In1',[(240.6,7.5),(229.5,7.5),(226.5,7.5),(225.45,8.55),(222.45,11.55),(222.45,14.55),(221.1,15.9)],
  [(240.6,7.5),(236.75,7.5),(231.55,12.7),(228.55,15.7),(227.55,14.7),(224.4,14.7),(222.3,16.8),(222,16.8)])]


def reference():
    old=read(E/'project.json')
    assert old['replay']and not old['release']and all(sha(OUT/k)==v for k,v in old['candidate'].items())
    return old['candidate']


def layout(text):
    for ref,(dx,dy)in MOVE.items():
        pos=text.index('(property "Reference" "'+ref+'"')
        start=text.rindex('\n\t(footprint',0,pos)
        origin,=re.findall(r'\(at [^)]+\)',text[start:pos])
        point=sx.loads(origin)
        assert point[2]==8.585
        point[1]=round(point[1]+dx,6)
        point[2]=round(point[2]+dy,6)
        point=[int(v)if isinstance(v,float)and v==int(v)else v for v in point]
        text=text[:start]+text[start:pos].replace(origin,sx.dumps(point))+text[pos:]
    keep={(net,l,a,b):(w,s)for net,l,w,a,b,s in segments(text)}
    extra=[]
    for net,layer,before,after in PATHS:
        layer+='.Cu'
        for x,y in zip(before,before[1:]):
            w,s=keep.pop((net,layer,x,y))
            assert s in text and w==.3
            text=text.replace(s,'')
        extra.extend(new(net,layer,w,i,j,'latch')for i,j in zip(after,after[1:]))
    pos=text.index('\n\t(segment')
    return text[:pos]+''.join(extra)+text[pos:]


def candidate(root):
    assert root.parent==L and root.name.startswith('.panel-')and not root.exists()
    for rel,v in reference().items():
        dst=root/rel
        dst.parent.mkdir(exist_ok=True,parents=True)
        if rel==str(NATIVE):dst.write_text(layout((OUT/NATIVE).read_text()))
        else:shutil.copyfile(OUT/rel,dst)
    print('leads.py',sha(root/NATIVE),flush=True)


if __name__=='__main__':
    assert __debug__
    candidate(Path(sys.argv[1]).resolve())
