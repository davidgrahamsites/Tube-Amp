"""Find escape routes on the eight-layer board. All routes start and end at physical vias."""
from design import *
from tempfile import TemporaryDirectory
import subprocess,collections,random
WIDTH=.32
VIA=.90
DRILL=.4
STACK=('In2.Cu','In5.Cu','In3.Cu','In4.Cu','B.Cu','F.Cu')
YSHIFT=96.0
IN=DATA/'contact_input.json'
OUT=DATA/'contact_routes.json'
def group_names(group):
    s=next(s for s in MAIN.with_suffix('.kicad_dru').read_text().splitlines() if group+' through air'in s)
    return set(re.findall("A.NetName == '([^']+)'",s))
HV=group_names('plates')
HIGH=group_names('bias')|group_names('dry')
def gap(n,other,surface):
    alert={n,other}
    if alert&HV:return 8 if surface else 5.5
    if alert&HIGH:return 4 if surface else 2.5
    return .3
def line(row):
    return ' '.join(map(str,row))+'\n'
def point(n,side,q,r=VIA/2):
    return [n,side,*q,*q,r]
def barriers():
    source=json.loads(IN.read_text())
    blocks=[[n,{'In3.Cu':'In5.Cu','In4.Cu':'In6.Cu'}.get(layer,layer),*v] for n,layer,*v in source['segments']]
    main=original()
    for ref,p in main['parts'].items():
        if ref in DISPLACED:continue
        for item in p['pads']:
            if item['xy'][1]>40:continue
            w,h=item['size']
            layer=('*'if item['drill'][0]else ('B.Cu'if p['back']else'F.Cu'))
            blocks.append(point(item['net'],layer,item['xy'],max(w,h)*.5 if item['shape']==0 else math.hypot(w,h)/2))
    for p in oldpads(main).values():blocks.append(point(p['net'],'*',p['xy']))
    for pin,v in contacts().items():
        blocks.append(point(v['net'],'*',v['via']))
        blocks.extend([v['net'],v['layer'],*a,*b,.24]for a,b in zip(v['stub'],v['stub'][1:]))
    return blocks
def path(n,side,a,b,exclusions,used,proc):
    surface=side in ('F.Cu','B.Cu')
    margin=2.5 if n in HIGH else 1.
    obstacles=[]
    for p,q in zip(contour(),contour()[1:]):
        obstacles.append([p[0],p[1]+YSHIFT,q[0],q[1]+YSHIFT,margin+.275])
    for name,layer,x,y,u,v,r in exclusions+used:
        if n==name or layer not in (side,'*'):continue
        obstacles.append([x,y+YSHIFT,u,v+YSHIFT,r+gap(n,name,surface)+WIDTH*.5+.10])
    min_y=Y+10.5
    proc.stdin.write(line([a[0],a[1]+YSHIFT,b[0],b[1]+YSHIFT,1.4,len(obstacles)+1]))
    proc.stdin.write(line([L,min_y+YSHIFT-.1,R,min_y+YSHIFT-.1,.23]))
    proc.stdin.write(''.join(map(line,obstacles)))
    proc.stdin.flush()
    ans=proc.stdout.readline().strip().split()
    if ans==['miss']:return
    assert ans
    steps=[[rounded(float(x)),rounded(float(y)-YSHIFT)]for x,y in zip(ans[::2],ans[1::2])]
    assert a==steps[0] and b==steps[-1]
    return dict(net=n,layer=side,points=steps,width=WIDTH,mm=rounded(sum(math.dist(a,b)for a,b in zip(steps,steps[1:]))))
def order():return ['B9','A5','B6','A2','B1','B3','A1','B5','A6','A3','A4']
def solve(edges,bars,proc,sequence,quiet=False):
    used=[];paths=[]
    for pin in sequence:
        p=edges[pin]
        pref=STACK
        options=[]
        for side in pref:
            trace=path(p['net'],side,p['via'],p['to'],bars,used,proc)
            if trace:
                score=trace['mm']+(0 if side.startswith('In')else 6.)
                options.append((score,trace))
        if not options:return paths,pin
        route=min(options,key=lambda pair:pair[0])[1]
        route['pin']=pin
        paths.append(route)
        pts=route['points']
        used.extend([route['net'],route['layer'],*a,*b,WIDTH/2]for a,b in zip(pts,pts[1:]))
        if not quiet:print(pin,route['net'],route['layer'],route['mm'],flush=True)
    return paths,None
def compile_tool(folder):
    file=Path(folder)/'route'
    subprocess.run(['clang++','-std=c++17','-O3',str(BASE/'panel/grid.cpp'),'-o',str(file)],check=True)
    return file
def route():
    targets=destinations();assert set(order())==set(targets)
    with TemporaryDirectory()as tmp:
        exe=compile_tool(tmp)
        with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)as proc:
            proc.stdin.write(line([398.,122.]))
            try:paths,miss=solve(targets,barriers(),proc,order())
            finally:proc.stdin.close()
            assert proc.wait()==0
    assert not miss,miss
    return dict(contacts=contacts(),routes=paths,removed=DISPLACED,joins=oldpads(original()),blade=contour(),release=False)
if __name__=='__main__':
    result=route()
    text=json.dumps(result,sort_keys=True,separators=(',',':'))+'\n'
    if sys.argv[1:]==['--save']:OUT.write_text(text)
    assert OUT.read_text()==text
