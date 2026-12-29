// Courtyard placement with fixed mechanical anchors, ranked links and pairwise copper space.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace std;
struct Point{double x,y;};
struct Loc{double x,y; int o;};
struct Pad{int net,level;double x,y,w,h,r;};
struct Link{int id,p,q;double weight;};
struct Body{
    string ref;
    double w,h,ax,ay,force;
    int mode,orient;
    vector<Pad> pads[4];
    vector<Link> links;
    Loc pos;
    double width(int a)const{return a%2?h:w;}
    double height(int a)const{return a%2?w:h;}
};
struct Step{double xmin,xmax,y;};
const int M=20;
static double gaps[M][M],edge[M];
static vector<Body> all;
static vector<Step> cuts;
static double W,H,penalty=1,problem=0;
static inline double sq(double u){return u*u;}
static inline double overlap(double a){return a<0? 3.0+3*(-a)+a*a:0.;}

static double price(int i,Loc a) {
    auto &p=all[i];
    double w=p.width(a.o), h=p.height(a.o);
    double cost=0,err=0;
    double x=a.x,y=a.y;
    double dx=x-p.ax,dy=y-p.ay;
    cost+=p.force*(.022*(dx*dx+dy*dy)+.4*(abs(dx)+abs(dy)));
    cost+=((a.o+p.orient)%2==0?0.0:2.8)+(a.o==p.orient?0.0:.28);
    double xl=x-w,xr=x+w,yt=y-h,yb=y+h;
    err+=overlap(xl-.32)+overlap(W-xr-.32)+overlap(yt-.32)+overlap(H-yb-.32);
    for(auto &cut:cuts)if(xr>cut.xmin-.45 && xl<cut.xmax+.45)
        err+=overlap(max({cut.y-yb-.45,cut.xmin-xr-.45,xl-cut.xmax-.45}));
    for(auto &z:p.pads[a.o]){
        double m=edge[z.level],l=x+z.x-z.w,r=x+z.x+z.w,t=y+z.y-z.h,b=y+z.y+z.h;
        err+=overlap(min({l,W-r,t,H-b})-m);
        for(auto &c:cuts)
            err+=overlap(max({c.y-b,c.xmin-r,l-c.xmax})-m);
    }
    for(int j=0;j<int(all.size());j++){
        if(j==i)continue;
        auto &q=all[j];Loc b=q.pos;
        double ax=x-b.x,ay=y-b.y;
        double gx=abs(ax)-w-q.width(b.o); if(gx>11.0)continue;
        double gy=abs(ay)-h-q.height(b.o); if(gy>11.0)continue;
        double sep=max(gx,gy);
        if(sep<.10)err+=overlap(sep-.10);
        cost+=.35*sq(max(0.,1.4-sep));
        if(sep<10.7)for(auto &u:p.pads[a.o])for(auto &v:q.pads[b.o]){
            if(u.net==v.net)continue;
            double g=gaps[u.level][v.level];
            double r=u.r+v.r;
            double aa=max(0.,abs(ax+u.x-v.x)-u.w-v.w+r);
            if(aa>g+r+3.7)continue;
            double bb=max(0.,abs(ay+u.y-v.y)-u.h-v.h+r);
            if(bb>g+r+3.7)continue;
            double d=sqrt(aa*aa+bb*bb)-r-g;
            err+=overlap(d);
            cost+=sq(max(0.,1.4-d))*.75;
            if(g>=2.5)cost+=sq(max(0.,3.55-d))*.93;
        }
    }
    for(const auto &link:p.links){
        auto &q=all[link.id];auto b=q.pos;
        double x1=x-b.x,y1=y-b.y;
        if(link.p>=0){
            auto &u=p.pads[a.o][link.p];
            auto &v=q.pads[b.o][link.q];
            x1+=u.x-v.x;
            y1+=u.y-v.y;
        }
        auto mx=max(abs(x1),abs(y1)),mn=min(abs(x1),abs(y1));
        cost+=link.weight*(mx+.38*mn+.003*sq(mx));
    }
    problem=err;
    return cost+penalty*err;
}

static mt19937 gen;
inline double roll(){return (double)gen()/4294967296.;}
inline double snap(double x){return round(x*10.)/10.;}
Loc candidate(const Body &p,double scale){
    Loc a=p.pos;
    double u=roll();
    if(u<.22){a.o=(a.o+1+(int)(roll()*3))%4;}
    if(u>.13){
        double move=roll();
        double jump=(move<.03)?(18.+scale):((move<.49)?scale:1.9);
        double dx=(roll()*2.-1.)*jump,dy=(roll()*2.-1.)*jump;
        if(move<.02){
            a.x=p.ax;a.y=p.ay;
            if(move<.008){a.x=snap(a.x+(roll()-.5)*134);a.y=snap(a.y+(roll()-.5)*80);}
        }
        if(roll()<.78)a.x=snap(a.x+dx);
        if(roll()<.78)a.y=snap(a.y+dy);
    }
    if(p.mode==2)a.o=p.orient;
    return a;
}

int main(){
    ios::sync_with_stdio(false);
    int n,l,c,L,seed,steps;
    if(!(cin>>W>>H>>n>>l>>c>>L>>seed>>steps))return 2;
    gen.seed(seed);
    for(int i=0;i<l;i++){
        cin>>edge[i];for(int j=0;j<l;j++)cin>>gaps[i][j];
    }
    cuts.resize(c);
    for(auto &x:cuts)cin>>x.xmin>>x.xmax>>x.y;
    all.resize(n);vector<int> movable;
    for(int i=0;i<n;i++){
        auto &p=all[i];int count;
        cin>>p.ref>>p.w>>p.h>>p.ax>>p.ay>>p.orient>>p.mode>>p.force>>count>>p.pos.x>>p.pos.y>>p.pos.o;
        if(!p.mode||p.mode==2)movable.push_back(i);
        for(int j=0;j<count;j++){
            Pad v;cin>>v.net>>v.level>>v.x>>v.y>>v.w>>v.h>>v.r;
            for(int k=0;k<4;k++){
                p.pads[k].push_back(v);swap(v.x,v.y);v.y=-v.y;swap(v.w,v.h);
            }
        }
    }
    for(int i=0;i<L;i++){
        int a,b,p,q;double w;cin>>a>>p>>b>>q>>w;
        all[a].links.push_back({b,p,q,w});all[b].links.push_back({a,q,p,w});
    }
    if(!cin||movable.empty())return 3;
    for(int s=0;s<steps;s++){
        double k=(double)s/steps;
        double temp=52.*exp(-7.9*k);
        penalty=2.2+exp(10*k);
        double scale=max(.31,14*exp(-4*k));
        for(size_t j=0;j<movable.size()*10;j++){
            int i=movable[gen()%movable.size()];
            auto &p=all[i];auto t=candidate(p,scale);
            if(t.x==p.pos.x && t.y==p.pos.y && t.o==p.pos.o)continue;
            double d=price(i,t)-price(i,p.pos);
            if(d<=0 || (d<temp*16 && roll()<exp(-d/temp)))p.pos=t;
        }
    }
    // Free a trapped body with a search of its local group. Keep anchors fixed.
    penalty=1000000.;
    if(steps>0)for(int pass=0;pass<2;pass++)for(int i:movable){
        auto &p=all[i];auto a=p.pos;
        double best=price(i,a);
        if(problem<=0)continue;
        for(int dy=-85;dy<=85;dy++)for(int dx=-90;dx<=90;dx++){
            for(int r=0;r<4;r++){
                if(p.mode==2 && r!=p.orient)continue;
                Loc b{snap(a.x+.6*dx),snap(a.y+.6*dy),r};
                if(b.x<1. || b.y<1. || b.x>W-1. || b.y>H-1.)continue;
                double v=price(i,b);
                if(v<best){best=v;p.pos=b;}
            }
        }
    }
    for(const auto &p:all)cout<<p.ref<<" "<<p.pos.x<<" "<<p.pos.y<<" "<<p.pos.o<<"\n";
}
