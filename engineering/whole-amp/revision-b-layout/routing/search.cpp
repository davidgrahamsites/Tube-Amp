// Weighted A* with extendable routed trees. Exclude the dedicated reference plane from signal routing.
#include "grid.hpp"
struct Item{
    float total,past;
    int k;
    bool operator<(const Item &q)const{
        return total>q.total || (total==q.total && past<q.past);
    }
};
vector<Point> Window::search(const vector<Terminal> &attached,const Terminal &end,const vector<Point> &tree,bool generous){
    int offx[8]={1,1,0,-1,-1,-1,0,1},offy[8]={0,1,1,1,0,-1,-1,-1};
    auto target=ends(end);
    if(target.empty())return {};
    priority_queue<Item> pq;
    double viaCost=job.penalty/h;
    bool ground=job.ground==net.id;
    if(ground)viaCost=2.5/h;
    Point finish=pos(target[0]);
    auto heuristic=[&](Point a){
        return (generous?1.035:1.15)*(octile(a.x-finish.x,a.y-finish.y)
                            +(((1<<a.l)&end.mask)?0.:viaCost));
    };
    auto start=[&](int k){
        Cell &z=cells[k];
        if(z.blocked==255 || z.prev!=-2)return;
        z.dist=0;z.prev=-1;
        pq.push({(float)heuristic(pos(k)),0,k});
    };
    for(auto &a:attached)for(int k:ends(a))start(k);
    for(auto p:tree)if(inside(p.x,p.y))start(key(p.x,p.y,p.l));
    int count=0;
    int finishK=-1;
    const int limit=job.budget*(generous?3:1);
    while(!pq.empty() && count<limit){
        auto [total,past,k]=pq.top();pq.pop();
        auto &now=cells[k];
        if(now.dist<past)continue;
        if(find(target.begin(),target.end(),k)!=target.end()){
            finishK=k;break;
        }
        count++;
        auto t=pos(k);
        float factor=1;
        if(ground)factor=(net.plane>>t.l)&1?.62:1.55;
        else if(t.l==planes-1)factor=1.07;
        else if(t.l)factor=1.15;
        for(int i=0;i<8;i++){
            int a=t.x+offx[i],b=t.y+offy[i];
            if(!inside(a,b))continue;
            int dest=key(a,b,t.l);
            auto &next=cells[dest];
            if(next.blocked==255)continue;
            float score=past+(i%2?1.41421356f:1.f)*(factor+next.blocked*.022f);
            if(next.dist<=score)continue;
            if(now.dir<8 && now.dir!=i){
                int delta=abs(now.dir-i);
                delta=min(delta,8-delta);
                if(delta>=3)continue;
                score+=(delta==1?.56:3.0)/h;
            }
            if(next.dist>score){
                next.dist=score;next.dir=i;next.prev=k;
                float f=score+heuristic({a,b,t.l});
                pq.push({f,score,dest});
            }
        }
        if(holes[k%area]==255 || now.dir==8)continue;
        for(int bits=net.allowed & ~(1<<t.l);bits;bits&=bits-1){
            int layer=__builtin_ctz((unsigned)bits);
            int dest=k%area+layer*area;
            Cell &next=cells[dest];
            if(next.blocked==255)continue;
            float score=past+viaCost;
            if(score<next.dist){
                next.dist=score;next.prev=k;next.dir=8;
                float f=score+heuristic({t.x,t.y,layer});
                pq.push({f,score,dest});
            }
        }
    }
    if(finishK==-1)return {};
    vector<Point> path;
    for(int k=finishK;k>=0;k=cells[k].prev)path.push_back(pos(k));
    return path;
}
