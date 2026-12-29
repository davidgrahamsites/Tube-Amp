/* Pan and zoom in physical millimeters. Both viewers look down from F.Cu. */
window.AmpViewport=class Panel {
  constructor(canvas,paint,read,choose) {
    this.canvas=canvas;
    this.paint=paint; this.read=read; this.choose=choose;
    this.ctx=canvas.getContext("2d",{alpha:false});
    this.box=null;this.drag=null;
    this.w=this.h=1;this.scale=1;this.x=this.y=0;
    const point=e=>{
      const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top];
    };
    canvas.addEventListener("pointerdown",e=>{
      if(!this.box)return;
      const [x,y]=point(e);
      this.drag={id:e.pointerId,x,y,bx:this.x,by:this.y,no:false};
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove",e=>{
      const [x,y]=point(e),t=this.drag;
      if(t&&t.id===e.pointerId){
        if(Math.hypot(x-t.x,y-t.y)>3)t.no=true;
        if(t.no){
          this.x=t.bx+x-t.x;this.y=t.by+y-t.y;this.refresh();
        }
      }
      if(this.box)this.read(...this.mm(x,y));
    });
    canvas.addEventListener("pointerup",e=>{
      const t=this.drag;
      if(!t||t.id!==e.pointerId)return;
      this.drag=null;
      const pos=this.mm(...point(e));
      if(!t.no)this.choose(...pos);
      this.read(...pos);
    });
    canvas.addEventListener("pointercancel",()=>{this.drag=null});
    canvas.addEventListener("wheel",e=>{
      if(!this.box||(!e.ctrlKey&&!e.metaKey))return;
      e.preventDefault();this.zoom(Math.exp(-e.deltaY*.006),...point(e));
    },{passive:false});
    canvas.addEventListener("keydown",e=>{
      const d={ArrowLeft:[1,0],ArrowRight:[-1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
      if(d){this.x+=d[0]*36;this.y+=d[1]*36;this.refresh()}
      else if(e.key==="+"||e.key==="=")this.zoom(1.45);
      else if(e.key==="-")this.zoom(1/1.45);
      else if(e.key==="0")this.fit(this.board);
      else return;
      e.preventDefault();
    });
    const bind=(id,fn)=>document.getElementById(id).addEventListener("click",fn);
    bind("zoomIn",()=>this.zoom(1.6));bind("zoomOut",()=>this.zoom(1/1.6));
    bind("fit",()=>this.fit(this.board));
    const resize=()=>{
      this.w=canvas.clientWidth;this.h=canvas.clientHeight;
      const ratio=Math.min(devicePixelRatio||1,3);
      canvas.width=Math.floor(this.w*ratio);canvas.height=Math.floor(this.h*ratio);
      if(this.box)this.fit(this.box);
    };
    new ResizeObserver(resize).observe(canvas);
    resize();
  }
  mm(x,y){return [(x-this.x)/this.scale,(y-this.y)/this.scale]}
  focus(board,region) {
    this.board=board;
    this.fit(region||board);
  }
  fit(a){
    if(!a)return;
    this.box=a;
    const [x,y,r,s]=a;
    this.scale=Math.min(65,(this.w-36)/Math.max(5,r-x),(this.h-42)/Math.max(5,s-y));
    this.x=(this.w-(x+r)*this.scale)/2;this.y=(this.h-(y+s)*this.scale)/2;
    this.refresh();
  }
  zoom(f,x=this.w/2,y=this.h/2){
    if(!this.box)return;
    const [u,v]=this.mm(x,y);
    this.scale=Math.min(90,Math.max(.4,this.scale*f));
    this.x=x-u*this.scale;this.y=y-v*this.scale;
    this.refresh();
  }
  refresh(){
    if(this.scheduled)return;
    this.scheduled=requestAnimationFrame(()=>{
      this.scheduled=0;
      const c=this.ctx,w=this.w,h=this.h,z=this.scale;
      c.setTransform(this.canvas.width/w,0,0,this.canvas.height/h,0,0);
      c.fillStyle="#0b1927";c.fillRect(0,0,w,h);
      if(!this.box)return;
      c.save();c.translate(this.x,this.y);c.scale(z,z);
      this.paint(c,z);c.restore();
      const length=[100,50,20,10,5,2,1,.5].find(n=>z*n<=85)||.5;
      const start=w-length*z-18;
      c.fillStyle="#071421dc";c.fillRect(start-10,h-32,length*z+25,32);
      c.fillStyle="#e3f3f8";c.font="11px system-ui";c.textAlign="center";
      c.fillText(length+" mm",start+length*z/2,h-17);
      c.fillRect(start,h-11,z*length,1.5);c.fillRect(start,h-14,1.5,5);c.fillRect(start+z*length,h-14,1.5,5);
    });
  }
};
