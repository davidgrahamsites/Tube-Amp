"""Drawing primitives for the control and hold sections. Coordinates use 1.27 mm units."""
from intent_g import LIB
from symbols_g import BLOCKS

class Draft:
    def __init__(self,s,translate):
        self.s=s
        self.names=translate
    def ref(self,r):
        return self.names.get(r,r)
    def part(self,r):
        return self.s.parts[self.ref(r)]
    def key(self,r,n):
        return self.ref(r)+'.'+str(n)
    def node(self,r,n):
        return self.part(r)['pins'][str(n)]
    def tag(self,r,n,side='R',length=4):
        name=self.node(r,n)
        if name:self.s.end(name,self.key(r,n),side,length)
    def legend(self,x,y,msg):
        self.s.text(x,y,msg,1.54,True)
    def note(self,x,y,msg):
        self.s.text(x,y,msg,1.33)
    def block(self,r,x,y,unit=1,leftright=None,skip=()):
        s=self.s
        data=self.part(r)
        if leftright is None:
            _,_,left,right=BLOCKS[data['device'].split(':')[1]]
        else:left,right=leftright
        h=2*max(len(left),len(right))+1
        s.part(self.ref(r),x,y,unit=unit,legend=(x,y-h-4,''))
        for col,face in ((left,'L'),(right,'R')):
            for n in col:
                if n and n not in skip:self.tag(r,n,face)
    def transistor(self,r,x,y):
        self.s.part(self.ref(r),x,y,legend=(x+6,y-2,'left'))
        x+=2
        self.tag(r,1,'L',6)
        for n,dy in ((2,1),(3,-1)):
            signal=self.node(r,n)
            self.s.net(signal,self.key(r,n),(x,y+8*dy),(x+5,y+8*dy))
            self.s.label(signal,(x+5,y+8*dy))
    def terminal(self,r,x,y):
        self.s.part(self.ref(r),x,y,flip=True,legend=(x+1,y-8,''))
        for n,v in ((1,1),(2,-1)):
            net=self.node(r,n)
            self.s.net(net,self.key(r,n),(x+9,y-1+v),(x+9,y-1+3*v),(x+14,y-1+3*v))
            self.s.label(net,(x+14,y-1+3*v))
    def probe(self,r,x,y):
        self.s.part(self.ref(r),x,y,legend=(x-3,y-5,'right'))
        self.tag(r,1)
    def string(self,refs,x,y,pitch=19):
        # A single series string, left to right. Keep intermediate node names on the wire.
        parts=refs.split()
        start=x
        for i,r in enumerate(parts):
            r=self.ref(r)
            x=start+pitch*i
            type_=self.s.parts[r]['device']
            diode=type_=='Device:D'
            assert diode or type_ in ('Device:R','Device:C','Device:C_Polarized','Device:L')
            self.s.part(r,x,y,horizontal=not diode,flip=diode,legend=(x,y-5,''))
            left=2 if diode else 1
            right=3-left
            if i:
                assert self.node(r,left)==end,(r,end,self.node(r,left))
                self.s.net(end,prev,self.key(r,left))
                self.s.label(end,(x-pitch+4,y))
            else:self.tag(r,left,'L',5)
            end=self.node(r,right)
            prev=self.key(r,right)
        self.tag(r,right,'R',5)
    def group(self,refs,x,y,step=14):
        for i,r in enumerate(refs.split()):self.string(r,x,y+i*step)
    def parallel(self,refs,x,y,dx=21):
        parts=refs.split()
        assert len(parts)>1
        for i,r in enumerate(parts):
            key=self.ref(r)
            a=x+dx*i
            self.s.part(key,a,y,legend=(a+3,y-1,'left'))
            for n,dy in ((1,-8),(2,8)):
                net=self.node(r,n)
                assert net==self.node(parts[0],n)
                self.s.net(net,(a,y+dy),self.key(r,n))
        for n,dy in ((1,-8),(2,8)):
            net=self.node(parts[0],n)
            self.s.net(net,(x,y+dy),(a,y+dy))
            self.s.label(net,(x,y+dy),'L')
    def flag(self,r,n,number):
        self.s.flag(self.node(r,n),number,*self.s.point(self.key(r,n)))
    def rail(self,r,n,y,side='R'):
        first=self.key(r,n)
        x,_=self.s.point(first)
        node=self.node(r,n)
        self.s.net(node,first,(x,y))
        self.s.label(node,(x,y),side)
