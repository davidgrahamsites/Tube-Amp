// Route one two-terminal trial on one layer. The caller owns all net and clearance rules.
// Use a 0.125 mm grid and exact obstacle distances. Align diagonal and axial steps.
#include <cmath>
#include <iostream>
#include <algorithm>
#include <queue>
#include <vector>
using namespace std;
struct state {
 int index;
 float score;
 bool operator<(const state& other)const {return score>other.score;}
};
const int dx[]={1,1,0,-1,-1,-1,0,1},dy[]={0,1,1,1,0,-1,-1,-1};
int main(){
 ios::sync_with_stdio(false);cin.tie(nullptr);
 const int s=8;
 double width,height;
 if(!(cin>>width>>height))return 2;
 int w=lround(width*s)+1,h=lround(height*s)+1;
 double x0,y0,x1,y1,edge;
 int n;
 while(cin>>x0>>y0>>x1>>y1>>edge>>n){
    vector<float> cost(w*h,1e8f),avoid(w*h,0);
    vector<int> prev(w*h,-1);
    for(int k=0;k<n;k++){
        double x,y,u,v,r;
        cin>>x>>y>>u>>v>>r;
        int left=max(0,(int)floor((min(x,u)-r-1)*s)),top=max(0,(int)floor((min(y,v)-r-1)*s));
        int right=min(w-1,(int)ceil((max(x,u)+r+1)*s)),bottom=min(h-1,(int)ceil((max(y,v)+r+1)*s));
        double len2=(x-u)*(x-u)+(y-v)*(y-v);
        for(int a=left;a<=right;a++)for(int b=top;b<=bottom;b++){
            double px=double(a)/s-x,py=double(b)/s-y;
            double t=len2<1e-9?0:clamp((px*(u-x)+py*(v-y))/len2,0.,1.);
            double separation=hypot(px-t*(u-x),py-t*(v-y))-r;
            float p=separation<0?1e7:separation<.38?.13:separation<.72?.025:0;
            avoid[a+w*b]=max(avoid[a+w*b],p);
        }
    }
    const int ex=lround(x1*s),ey=lround(y1*s),limit=ceil(edge*s);
    int start=lround(x0*s)+w*lround(y0*s),end=ex+w*ey;
    if(start<0||end<0||start>=w*h||end>=w*h)return 3;
    priority_queue<state> todo;
    if(avoid[start]<1e6&&avoid[end]<1e6)todo.push({start,0});
    cost[start]=0;
    while(!todo.empty()){
        state top=todo.top();todo.pop();
        int v=top.index;
        if(v==end)break;
        for(int i=0;i<8;i++){
            int a=v%w+dx[i],b=v/w+dy[i],j=a+w*b;
            if(a<limit||a>=w-limit||b<limit||b>=h-limit||avoid[j]>=1e6)continue;
            float d=cost[v]+((i&1)?1.414214f:1.0f)+avoid[j]+((prev[v]>=0&&j-v!=v-prev[v])?4.6f:0.f);
            if(d+.0005f>=cost[j])continue;
            cost[j]=d;prev[j]=v;
            int small=min(abs(a-ex),abs(b-ey)),big=max(abs(a-ex),abs(b-ey));
            todo.push({j,d+big+.414214f*small});
        }
    }
    if(prev[end]<0){cout<<"miss"<<endl;continue;}
    vector<int> path={end};
    int v=end;
    while(v!=start){
        int u=prev[v];
        if(u==start||v-u!=u-prev[u])path.push_back(u);
        v=u;
    }
    reverse(path.begin(),path.end());
    cout.precision(9);
    for(size_t i=0;i<path.size();i++){
        int j=path[i];double x=double(j%w)/s,y=double(j/w)/s;
        if(!i){x=x0;y=y0;}
        if(i+1==path.size()){x=x1;y=y1;}
        cout<<x<<" "<<y<<" ";
    }
    cout<<endl;
 }
}
