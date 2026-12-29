"""Reform the front panel fanout to use the same numbered contacts 3 mm toward the front."""
from panel import *


def segments(text):
    for t in re.findall(r'\n\t\(segment\b.+?\n\t\)',text,re.S):
        r=sx.loads(t)
        yield (one(r,'net')[1],one(r,'layer')[1],one(r,'width')[1],tuple(one(r,'start')[1:]),tuple(one(r,'end')[1:]),t)


def new(net,layer,width,a,b,domain='panel'):
    dx,dy=[abs(v-u)for v,u in zip(a,b)]
    assert max(dx,dy)>0 and (min(dx,dy)==0 or abs(dx-dy)<.00001),(net,a,b)
    fmt=lambda v:f'{v[0]:.6f} {v[1]:.6f}'
    row=f'(start {fmt(a)}) (end {fmt(b)}) (width {width:g}) (layer "{layer}") (net "{net}")'
    row=re.sub(r'(?<!\S)(-?\d+)\.000000(?=[ )])',r'\1',row)
    identity=f'(start {fmt(a)}) (end {fmt(b)}) (width {width:g}) (layer "{layer}") (net "{net}")'
    return f'\n\t(segment {row} (uuid "{uuid.uuid5(uuid.NAMESPACE_URL,domain+"/"+identity)}"))'


def shift(text):
    def header(hit):
        fp=sx.loads(hit[0])
        origin=one(fp,'at')
        assert origin[2]==11.585
        origin[2]=8.585
        fields={r[1]:r for r in items(fp,'property')}
        one(fields['Reference'],'at')[1:]=[1.5,-6,0]
        one(fields['Value'],'at')[1:]=[1.5,7.51,0]
        return '\n\t'+sx.dumps(fp)
    text,n=re.subn(r'\n\t\(footprint "Connector_Molex:'+re.escape(SECOND)+r'".*?\)(?=\n\t\()',header,text,flags=re.S)
    assert n==8,n
    def route(net,layer,w,a,b):
        def front(p):return p[0],round(p[1]-3.,6)
        f,g=front(a),front(b)
        if net=='CLEAN_OUT'and layer=='F.Cu':
            if a==(225.6,4.35):return [(228.7,2.7),(130.75,2.7)]
            if a==(237.9,16.649999):return [a,(237.9,11.9),(228.7,2.7)]
            if a==(133.35,4.35):return [(130.75,2.7),(128.25,5.2),b]
        if net in ('CL_BASS_TOP','CL_TREBLE_W'):return [f,g]
        if net=='CL_BASS_BOTTOM':
            if layer=='In3.Cu':
                if a==(49.2,10.2):return [f,(43.4,7.2),(41.8,5.6),(38.4,5.6),(36.8,7.2),g]
                if a==(20.4,13.65)and b==(16.35,13.65):return [f,(19.35,10.65),(16.35,13.65)]
                return [f,g]
            if b==(53.55,14.55):return [a,b,g]
        if net=='CL_TREBLE_TOP'and a[1]<12.:
            if a==(25.65,10.35):return [f,(32,7.35),(35,10.35),b]
            if a==(42,10.35):return None
            return [f,g]
        if net=='CL_G2'and a==(84.45,11.55):return [f,(86.45,8.55),(103.8,25.9),b]
        if net=='GND'and layer=='In1.Cu':
            if a==(81.45,14.55):return [f,(78.45,8.55),(76.5,8.55),(70.5,14.55)]
            if a==(133.5,14.55)or a==(354.45,14.55):return [f,b]
            if a==(225.45,11.55)or a==(357.45,11.55):return [f,g]
            if a==(229.5,7.5):return [a,(226.5,7.5),g]
            if a==(222.45,14.55):return [f,(222.45,14.55),b]
            if b==(357.45,11.55):return [a,(371.1,20.2),(359.45,8.55),g]
        if net=='PRES_TOP':
            if a==(354.45,11.55):return [f,g]
            if a==(355.8,12.9):return [f,b]
        if net=='DR_GAIN_TOP':
            if a==(133.5,11.55):return [f,g]
            if a==(132.3,12.75):return [f,b]
        if net=='DR_GAIN_W'and a==(136.5,11.55):return [f,(138.5,8.55),(142.95,13),b]
        if net=='DR_TREBLE_W'and layer=='B.Cu':
            if a==(200.4,3):return [a,(194.85,8.55)]
            if a==(191.85,11.55):return [(194.85,8.55),g]
        if net=='DR_BASS_TOP':
            if layer=='F.Cu'and a[1]<15.:return [f,g]
            if layer=='In2.Cu':
                if a==(201.45,11.55):return [f,g]
                if a==(202.8,12.9):return [f,b]
        if net=='DR_TREBLE_TOP':
            if a==(173.55,11.55):return [f,g]
            if a==(172.2,12.9):return [f,b]
        if net=='DR_BASS_BOTTOM':
            if layer=='F.Cu':
                if a==(214.05,12.9):return [(209.,9.9),g]
                if a==(214.65,13.5):return [(210.35,8.55),(209.,9.9)]
                if a==(220.5,13.5):return [(220.50,8.55),(210.35,8.55)]
                if a==(222.45,11.55):return [f,(220.50,8.55)]
                return [f,g]
            if a==(198.45,14.55):return [f,a,b]
    extra=[new('CL_BASS_TOP','F.Cu',.3,(40.05,4.95),(40.05,7.95))]
    for net,layer,w,a,b,s in list(segments(text)):
        if min(a[1],b[1])>14.6:continue
        path=route(net,layer,w,a,b)
        if path:
            text=text.replace(s,'')
            extra.extend(new(net,layer,w,i,j)for i,j in zip(path,path[1:]))
    pos=text.index('\n\t(segment')
    return text[:pos]+''.join(extra)+text[pos:]


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),shift)
