"""Compile the shared routing kernel for this carrier without editing the host boards."""
from pathlib import Path
from subprocess import run
from board_model_g import HERE
import sys,hashlib

ENGINE=HERE.parents[1]/'revision-b-layout/routing'
EXTRA=HERE/'plane_g.hpp'


def change(code,before,after):
    assert code.count(before)==1,before
    return code.replace(before,after)


def compile_router(folder):
    assert folder.name=='carrier-g'
    source={f:(ENGINE/f).read_text()for f in ('grid.hpp','field.cpp','search.cpp','connect.cpp')}
    code=change(source['connect.cpp'],'net.width<.3','net.width<.2')
    code=change(code,'np<2','np<(net.plane?1:2)')
    code=change(code,'static void route(Project &p,const Net &net){',"static void power(Project &p,const Net &net){\n    for(auto &pad:net.pads){\n        Window grid(p,net,pad,pad,7.);\n        auto path=grid.search({pad},pad,{},false);\n        if(path.empty()){\n            cout<<\"X \"<<net.name<<\" \"<<pad.name<<\" plane\\n\";\n            continue;\n        }\n        reverse(path.begin(),path.end()); auto tip=path.back();\n        path.push_back({tip.x,tip.y,p.n-1-tip.l});\n        vector<Point> tree;\n        append(p,net,path,tree);\n    }\n}"+'\nstatic void route(Project &p,const Net &net){\n    if(net.plane){ power(p,net); return; }')
    code=change(code,'{5.,14.,32.,74.}','{4.,10.,20.,30.}')
    source['connect.cpp']=code
    code=change(source['search.cpp'],'struct Item{',EXTRA.read_text()+'\nstruct Item{')
    code=change(code,'auto heuristic=[&](Point a){','auto heuristic=[&](Point a){\n        if(net.plane)return 0.;')
    code=change(code,'if(find(target.begin(),target.end(),k)!=target.end()){',
        'if(net.plane?(holes[k%area]!=255 && has_plane(net.name,pos(k).x*h,pos(k).y*h)):find(target.begin(),target.end(),k)!=target.end()){')
    code=change(code,'if(holes[k%area]==255 || now.dir==8)','if(net.plane || holes[k%area]==255 || now.dir==8)')
    # Reuse a nearby complete via or leave enough copper for two separate annuli.
    code=change(code,'auto target=ends(end);','''auto target=ends(end);
    auto legal=[&](int k){
        auto t=pos(k);
        if(!has_plane(net.name,t.x*h,t.y*h))return false;
        bool clear=holes[k%area]!=255;
        for(auto &z:job.blocks)if(z.kind==5){
            double d=sq(t.x*h-z.x)+sq(t.y*h-z.y);
            if(z.id==net.id && d<1.e-10)return true;
            if(d<sq(job.via*.5+z.r+.21))clear=false;
        }
        return clear;
    };''')
    code=change(code,'holes[k%area]!=255 && has_plane(net.name,pos(k).x*h,pos(k).y*h)','legal(k)')
    # A route can fail early at a congested source. Preserve the upper search bound.
    code=change(code,'(generous?1.035:1.15)','(generous?1.17:1.32)')
    source['search.cpp']=code
    code=change(source['field.cpp'],'rv=viaSpace+hold+.033,rf=face+w+.04,ri=air+w+.04','rv=viaSpace+hold+.014,rf=face+w+.017,ri=air+w+.017')
    source['field.cpp']=code
    for file,lines in source.items():(folder/file).write_text(lines)
    run(['clang++','-std=c++17','-O3','field.cpp','search.cpp','connect.cpp','-o','route_g'],cwd=folder,check=True)
    print('kernel_g.py',hashlib.sha256(''.join(source.values()).encode()).hexdigest())


if __name__=='__main__':
    assert __debug__
    compile_router(Path(sys.argv[1]).resolve())
