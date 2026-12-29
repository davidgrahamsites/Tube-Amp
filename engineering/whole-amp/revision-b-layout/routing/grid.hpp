// Millimeters in physical geometry. Grid integers only for the search.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <queue>
#include <set>
#include <string>
#include <vector>
#include <limits>
#include <array>
using namespace std;
struct Obstacle{
    double x,y,u,v,a,b,r;
    int mask,id,level,kind; // land, conductor, slot, mount, tie, via
};
struct Terminal{
    double x,y,w,h,r;
    int mask;
    string name;
};
struct Net{
    int id,level,allowed,plane;
    string name;
    double width,edge;
    vector<Terminal> pads;
};
struct Cut{double a,b,d;};
struct Project{
    double w,d,h,via,penalty;
    int n,ground,budget;
    vector<Obstacle> blocks;
    vector<Net> nets;
    vector<Cut> cuts;
    double air[18][18],face[18][18];
    int mask()const{return (1<<n)-1;}
    int outer()const{return 1|(1<<(n-1));}
    void read();
};
struct Point{int x,y,l;};
inline double sq(double v){return v*v;}
inline double octile(double x,double y){
    x=abs(x);y=abs(y);
    return max(x,y)+.414213562373095*min(x,y);
}
struct Cell{
    float dist=numeric_limits<float>::infinity();
    int prev=-2;
    unsigned char blocked=0;
    signed char dir=9;
};
struct Window{
    const Project &job;
    const Net &net;
    int x0,y0,nx,ny,area,planes;
    double h,w;
    vector<Cell> cells;
    vector<unsigned char> holes;
    Window(const Project &,const Net&,const Terminal&,const Terminal&,double more);
    int key(int x,int y,int l)const{return x-x0+(y-y0)*nx+l*area;}
    Point pos(int t)const{return {t%nx+x0,(t%area)/nx+y0,t/area};}
    bool inside(int x,int y)const{return x>=x0 && x<x0+nx && y>=y0 && y<y0+ny;}
    void mark(const Obstacle&);
    void boundaries();
    vector<int> ends(const Terminal&)const;
    vector<Point> search(const vector<Terminal>&,const Terminal&,const vector<Point>&,bool);
};
