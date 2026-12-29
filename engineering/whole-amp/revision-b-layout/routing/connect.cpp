// Route every branch back to its own net. Leave failed branches explicit.
#include "grid.hpp"

void Project::read(){
    int levels,nc,nb,nn;
    cin>>w>>d>>h>>n>>levels>>nc>>nb>>nn>>ground>>via>>penalty>>budget;
    if(!cin||levels>18||n>16||h<.05||h>.25)throw runtime_error("invalid grid");
    for(int i=0;i<levels;i++)for(int j=0;j<levels;j++)cin>>air[i][j]>>face[i][j];
    cuts.resize(nc);
    for(auto &c:cuts)cin>>c.a>>c.b>>c.d;
    blocks.resize(nb);
    for(auto &z:blocks)cin>>z.x>>z.y>>z.u>>z.v>>z.a>>z.b>>z.r>>z.mask>>z.id>>z.level>>z.kind;
    nets.resize(nn);
    for(auto &net:nets){
        int np=0;
        cin>>net.id>>net.name>>net.width>>net.level>>net.edge>>np>>net.allowed>>net.plane;
        if(np<2 || np>1000 || net.width<.3 || net.allowed<=0 || net.allowed>mask())throw runtime_error("invalid net "+net.name);
        net.pads.resize(np);
        for(auto &p:net.pads)cin>>p.x>>p.y>>p.w>>p.h>>p.r>>p.mask>>p.name;
        if(!cin)throw runtime_error("missing inputs");
    }
}
static void append(Project &p,const Net &net,const vector<Point> &path,vector<Point>& tree){
    Point from=path.front();
    for(size_t i=0;i<path.size();i++){
        Point to=path[i];
        tree.push_back(to);
        if(i==0)continue;
        Point prev=path[i-1];
        if(prev.l!=to.l){
            double x=to.x*p.h,y=to.y*p.h;
            for(int l=0;l<p.n;l++)if(net.allowed>>l&1)tree.push_back({to.x,to.y,l});
            p.blocks.push_back({x,y,x,y,0,0,p.via/2,p.mask(),net.id,net.level,5});
            cout<<"V "<<net.name<<" "<<x<<" "<<y<<"\n";
            from=to;
            continue;
        }
        if(i+1<path.size()){
            Point next=path[i+1];
            if(next.l==to.l && prev.x+next.x==2*to.x && prev.y+next.y==2*to.y)continue;
        }
        double x=from.x*p.h,y=from.y*p.h,u=to.x*p.h,v=to.y*p.h;
        p.blocks.push_back({x,y,u,v,0,0,net.width/2,1<<to.l,net.id,net.level,1});
        cout<<"T "<<net.name<<" "<<to.l<<" "<<x<<" "<<y<<" "<<u<<" "<<v<<" "<<net.width<<"\n";
        from=to;
    }
}
static void route(Project &p,const Net &net){
    vector<Terminal> remaining(net.pads.begin()+1,net.pads.end()),ready{net.pads[0]};
    vector<Point> tree;
    vector<Terminal> missed;
    int retry=0;
    while(!remaining.empty()){
        double best=1e20;int at=-1;
        Terminal src;
        for(int i=0;i<(int)remaining.size();i++){
            auto &a=remaining[i];
            for(auto &b:ready){
                double length=octile(a.x-b.x,a.y-b.y);
                if(length<best){best=length;at=i;src=b;}
            }
        }
        auto end=remaining[at];
        remaining.erase(remaining.begin()+at);
        vector<Point> path;
        for(double extra:{5.,14.,32.,74.}){
            Window grid(p,net,end,src,extra);
            if(grid.ends(end).empty())break;
            path=grid.search(ready,end,tree,extra>18);
            if(!path.empty())break;
            if(grid.nx*p.h>p.w && grid.ny*p.h>p.d)break;
        }
        if(!path.empty()){
            append(p,net,path,tree);
            ready.push_back(end);
        }else if(!retry)missed.push_back(end);
        else cout<<"X "<<net.name<<" "<<end.name<<" "<<src.name<<"\n";
        if(remaining.empty() && !retry){
            retry=1;
            if(ready.size()==1 && missed.size()>1){
                missed.push_back(ready[0]);ready[0]=missed[0];missed.erase(missed.begin());
            }
            remaining.swap(missed);
        }
    }
}
int main(){
    ios::sync_with_stdio(false);
    Project p;
    p.read();
    for(auto &net:p.nets)route(p,net);
}
