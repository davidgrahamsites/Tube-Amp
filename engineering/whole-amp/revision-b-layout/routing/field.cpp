// Build the local distance field. A mechanical hole has no conductive net.
#include "grid.hpp"

Window::Window(const Project &p,const Net &q,const Terminal &a,const Terminal &b,double extra)
:job(p),net(q),h(p.h),w(q.width/2){
    x0=max(0,int(floor((min(a.x,b.x)-extra)/h)));
    y0=max(0,int(floor((min(a.y,b.y)-extra)/h)));
    nx=min(int(p.w/h),int(ceil((max(a.x,b.x)+extra)/h)))-x0+1;
    ny=min(int(p.d/h),int(ceil((max(a.y,b.y)+extra)/h)))-y0+1;
    area=nx*ny;planes=p.n;
    cells.resize(area*planes);
    holes.resize(area);
    boundaries();
    for(auto &o:p.blocks)mark(o);
}
void Window::boundaries(){
    double border=max(1.,net.edge)+.06;
    double via=job.via*.5;
    for(int j=0;j<ny;++j)for(int i=0;i<nx;++i){
        double x=(x0+i)*h,y=(y0+j)*h;
        double margin=min({x,y,job.w-x,job.d-y});
        for(auto c:job.cuts){
            double dx=max({c.a-x,x-c.b,0.});
            double dy=max(c.d-y,0.);
            if(y>=c.d && dx==0)margin=-1;
            else margin=min(margin,sqrt(sq(dx)+sq(dy)));
        }
        int k=j*nx+i;
        if(margin<border+via)holes[k]=255;
        if(margin<border+w)for(int l=0;l<planes;l++)cells[k+l*area].blocked=255;
    }
}
void Window::mark(const Obstacle &z){
    const bool same=z.id==net.id;
    if(same && z.kind==1)return;
    bool tie=z.kind==4;
    bool ownTie=tie && (net.name=="GND"||net.name=="DRIVE_REF"||net.name=="PICKUP_REF");
    double air=job.air[net.level][z.level],face=job.face[net.level][z.level];
    if(z.kind==3)air=face=max(.45,face);
    double hold=job.via*.5;
    double viaSpace=(z.mask&job.outer())?face:air;
    if(same)viaSpace=z.kind==5?.24:.15;
    double rv=viaSpace+hold+.033,rf=face+w+.04,ri=air+w+.04;
    double soft=face>=2.5?.37:.29;
    double bound=z.r+max(rv,max(rf,ri))+soft;
    double minx=min(z.x,z.u)-z.a-bound,maxx=max(z.x,z.u)+z.a+bound;
    double miny=min(z.y,z.v)-z.b-bound,maxy=max(z.y,z.v)+z.b+bound;
    if(maxx<x0*h || minx>=(x0+nx)*h || maxy<y0*h || miny>=(y0+ny)*h)return;
    int l=max(0,int(ceil(minx/h))-x0),r=min(nx-1,int(floor(maxx/h))-x0);
    int t=max(0,int(ceil(miny/h))-y0),b=min(ny-1,int(floor(maxy/h))-y0);
    double dx=z.u-z.x,dy=z.v-z.y,inv=dx*dx+dy*dy;
    inv=inv?1/inv:0;
    for(int j=t;j<=b;++j){
        double y=(j+y0)*h-z.y;
        int left=l,right=r;
        if(dx!=0 && dy!=0 && abs(dx)==abs(dy)){
            double cx=(z.x+y*dx/dy)/h-x0;
            left=max(l,(int)floor(cx-bound*1.42/h-1));
            right=min(r,(int)ceil(cx+bound*1.42/h+1));
        }
        for(int i=left;i<=right;++i){
            double x=(i+x0)*h-z.x;
            double f=clamp((x*dx+y*dy)*inv,0.,1.);
            double xx=max(0.,abs(x-f*dx)-z.a),yy=max(0.,abs(y-f*dy)-z.b);
            double d=xx*xx+yy*yy;
            if(d>bound*bound)continue;
            d=sqrt(d)-z.r;
            int k=j*nx+i;
            if(d<rv)holes[k]=255;
            if(same || ownTie)continue;
            for(int mask=z.mask&net.allowed;mask;mask&=mask-1){
                int layer=__builtin_ctz((unsigned)mask);
                double g=d-((job.outer()>>layer&1)?rf:ri);
                if(g>=soft)continue;
                auto &v=cells[k+area*layer].blocked;
                int c=g<-.0000001?255:int(22*(1.-g/soft));
                if(c>v)v=c;
            }
        }
    }
}

vector<int> Window::ends(const Terminal &a)const{
    vector<int> keys;
    // Start at pad centers. A fine-pitch device may require a launch toward the toe.
    int cx=lround(a.x/h),cy=lround(a.y/h);
    for(int bits=a.mask&net.allowed;bits;bits&=bits-1){
        int layer=__builtin_ctz((unsigned)bits);
        double best=1e9;
        int pick=-1;
        int sx=int(.52*a.w/h+1),sy=int(.52*a.h/h+1);
        for(int i=cx-sx;i<=cx+sx;i++)for(int j=cy-sy;j<=cy+sy;j++){
            if(!inside(i,j))continue;
            double x=abs(i*h-a.x),y=abs(j*h-a.y);
            double dx=max(0.,x-a.w*.5+a.r),dy=max(0.,y-a.h*.5+a.r);
            if(x>a.w*.5-.01 || y>a.h*.5-.01 || dx*dx+dy*dy>sq(a.r)+.00001)continue;
            int k=key(i,j,layer);
            if(cells[k].blocked==255)continue;
            double r=sq(x)+sq(y);
            if(r<best){best=r;pick=k;}
        }
        if(pick!=-1)keys.push_back(pick);
    }
    return keys;
}
