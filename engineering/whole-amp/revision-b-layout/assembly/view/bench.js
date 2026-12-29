// Camera, lighting and picking. The assembly data stays in board coordinates.
import {T,OrbitControls,RoomEnvironment} from './renderer.js';
import {PlugView} from './plug.js';
import {assembled} from './pair.js';
import {model,dispose} from './board.js';
const V=(...a)=>new T.Vector3(...a);
const directions={angle:[.34,1.13,1.09],top:[0,1,.0001],bottom:[0,-1,.0001],side:[.14,.22,1]};
export class Bench{
  constructor(canvas,pick){
    this.canvas=canvas;this.plug=new PlugView(this);
    const gpu=this.gpu=new T.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});
    gpu.setPixelRatio(Math.min(devicePixelRatio,2));gpu.outputColorSpace=T.SRGBColorSpace;
    gpu.shadowMap.enabled=true;gpu.shadowMap.type=T.PCFSoftShadowMap;
    gpu.shadowMap.autoUpdate=false;
    const scene=this.scene=new T.Scene();
    const camera=this.eye=new T.OrthographicCamera(-100,100,80,-80,.2,6000);
    const controls=this.controls=new OrbitControls(camera,canvas);
    controls.enableDamping=false;controls.screenSpacePanning=true;
    controls.minZoom=.3;controls.maxZoom=45;controls.zoomToCursor=true;
    controls.addEventListener('change',()=>this.draw());
    const pm=new T.PMREMGenerator(gpu);
    const room=new RoomEnvironment();
    scene.environment=pm.fromScene(room,.04).texture;scene.environmentIntensity=.58;
    pm.dispose();room.dispose();
    const sun=this.sun=new T.DirectionalLight(0xfff2e2,1.92);
    sun.position.set(-118,390,95);
    sun.castShadow=true;
    sun.shadow.mapSize.set(2048,2048);
    sun.shadow.bias=-.00008;sun.shadow.normalBias=.05;sun.shadow.radius=3;
    const fill=new T.DirectionalLight(0xd5e8ff,.85);
    fill.position.set(40,-110,-90);
    const rim=new T.DirectionalLight(0xdaeeff,.62);
    rim.position.set(120,110,-260);
    scene.add(sun,fill,rim,new T.HemisphereLight(0xe6f1ff,0xe9c8ba,.83));
    this.floor=new T.Mesh(new T.PlaneGeometry(1800,1420),new T.ShadowMaterial({opacity:.145,color:0x283341,transparent:true,depthWrite:false}));
    this.floor.rotation.x=-Math.PI/2;
    this.floor.receiveShadow=true;scene.add(this.floor);
    const obs=new ResizeObserver(()=>this.resize());
    obs.observe(canvas);this.resize();
    let begin;
    canvas.addEventListener('pointerdown',e=>{begin=[e.clientX,e.clientY,e.button]});
    canvas.addEventListener('pointerup',e=>{
      if(!begin||begin[2]||Math.hypot(e.clientX-begin[0],e.clientY-begin[1])>4||!this.unit)return;
      const rect=canvas.getBoundingClientRect();
      const pointer=new T.Vector2(2*(e.clientX-rect.left)/rect.width-1,1-2*(e.clientY-rect.top)/rect.height);
      const ray=new T.Raycaster();
      ray.setFromCamera(pointer,camera);
      const hits=ray.intersectObjects(this.unit.pair||this.unit.components.visible?[this.unit.deck]:[this.unit.base],true);
      if(!hits.length)return;
      let hit=hits[0],o=hit.object;
      while(o&&!o.userData.ref)o=o.parent;
      if(o){pick(o.userData.ref);return;}
      if(this.unit.pair)return;
      const x=hit.point.x+this.unit.x0,y=hit.point.z+this.unit.z0;
      const rear=camera.position.y<0;
      let best=2.1,ref=null;
      for(const [r,p]of Object.entries(this.unit.d.parts)){
        const [show,side,tx,ty]=p.legend;
        const [a,b,c,d]=p.yard;
        const delta=Math.min(p.rear===rear?Math.hypot(Math.max(0,a-x,x-c),Math.max(0,b-y,y-d)):Infinity,
          show&&side.startsWith(rear?'B':'F')?Math.hypot(tx-x,ty-y):Infinity);
        if(delta<best){best=delta;ref=r}
      }
      if(ref)pick(ref);
    });
  }
  resize(){
    const w=this.canvas.clientWidth,h=this.canvas.clientHeight;
    if(!w||!h)return;
    this.gpu.setSize(w,h,false);this.ratio=w/h;
    if(this.unit)this.fit(this.positionMode||'angle');
  }
  draw(){
    if(!this.unit||this.pending)return;
    this.pending=requestAnimationFrame(()=>{
      this.pending=0;
      this.floor.visible=this.eye.position.y>1;
      this.gpu.render(this.scene,this.eye);
    });
  }
  async load(packet,active){
    const unit=await (packet.design.pair?assembled:model)(packet,this.gpu.capabilities.maxTextureSize);
    if(!active()){dispose(unit.deck);return;}
    this.clear();
    if(this.unit){this.scene.remove(this.unit.deck);dispose(this.unit.deck);}
    this.unit=unit;
    const a=Math.hypot(unit.w,unit.h)*.59;
    const light=this.sun.shadow.camera;
    Object.assign(light,{left:-a,right:a,top:a,bottom:-a,near:10,far:760});
    light.updateProjectionMatrix();
    const bounds=new T.Box3().setFromObject(unit.deck);
    this.floor.position.y=bounds.min.y-1.5;
    this.scene.add(unit.deck);
    this.gpu.shadowMap.needsUpdate=true;
    this.fit('angle');
    return unit;
  }
  frame(target,dir,scale){
    const c=this.eye;
    this.controls.target.copy(target);
    c.position.copy(target).addScaledVector(dir.normalize(),690);
    c.up.set(0,1,0);c.lookAt(target);
    const half=scale/2;
    Object.assign(c,{left:-half*this.ratio,right:half*this.ratio,top:half,bottom:-half,zoom:1});
    c.updateProjectionMatrix();this.controls.update();this.draw();
  }
  fit(mode='angle'){
    this.positionMode=mode;
    const {w,h,deck}=this.unit;
    if(this.unit.pair){
      const close=mode==='join';
      this.unit.changes(close?24:mode==='lift'?12:mode==='apart'?54:0);
      this.gpu.shadowMap.needsUpdate=true;
      if(close){this.frame(this.unit.socket.clone().add(V(0,8,0)),V(.25,-.22,-1),Math.max(73,114/this.ratio));return;}
      if(mode==='bottom'){this.frame(V(0,14,0),V(-.3,.44,-1.35),Math.max(315,450/this.ratio));return;}
      const box=new T.Box3().setFromObject(deck);
      const center=box.getCenter(V());
      const dir=V(.47,.72,1.68);
      this.frame(center,dir,100);
      this.eye.updateMatrixWorld();
      const dim=box.applyMatrix4(this.eye.matrixWorldInverse).getSize(V());
      this.frame(center,dir,Math.max(dim.x/this.ratio,dim.y)*1.045);
      return;
    }
    const d=V(...directions[mode]);
    if(mode==='angle'&&this.unit.d.model==='Main_P1.kicad_pcb')d.set(.28,1.65,1.23);
    else if(mode==='angle'&&w/h<2)d.set(.54,1.33,1.19);
    const bounds=new T.Box3().setFromObject(deck);
    const target=bounds.getCenter(V());
    this.frame(target,d,100);
    this.eye.updateMatrixWorld();
    const view=bounds.clone().applyMatrix4(this.eye.matrixWorldInverse).getSize(V());
    const size=Math.max(view.x/this.ratio,view.y);
    this.frame(target,d,size*1.102);
  }
  clear(){
    this.plug.clear();
    if(!this.marker)return;
    this.scene.remove(this.marker);this.marker.geometry.dispose();this.marker.material.dispose();
    this.marker=null;
  }
  select(ref,move=false,legend=false){
    this.clear();
    const unit=this.unit,p=unit.d.parts[ref];
    const [a,b,c,d]=p.yard;
    const [visible,side,tx,ty]=p.legend;
    const back=legend?side.startsWith('B'):p.rear;
    let x=(a+c)*.5-unit.x0,z=(b+d)*.5-unit.z0,dx=(c-a)/2+.5,dz=(d-b)/2+.5;
    if(legend&&visible){x=tx-unit.x0;z=ty-unit.z0;dx=2.7;dz=1.3;}
    const high=unit.components.visible?p.height||0:0;
    const y=back?-high-.15:unit.d.thickness+high+.15;
    const g=new T.BufferGeometry();
    const v=[],s=Math.min(dx,dz)*.6;
    for(const u of [-1,1])for(const t of [-1,1]){
      const l=x+u*dx,m=z+t*dz;
      v.push(l-u*s,y,m,l,y,m,l,y,m,l,y,m-t*s);
    }
    g.setAttribute('position',new T.Float32BufferAttribute(v,3));
    this.marker=new T.LineSegments(g,new T.LineBasicMaterial({color:0xff571b,depthTest:false,depthWrite:false,transparent:true}));
    this.marker.renderOrder=999;
    this.scene.add(this.marker);
    if(move){
      this.frame(V(x,y*.46,z),back?V(0,-1,.0001):legend?V(0,1,.0001):V(.08,1,.43),
        Math.max(18,dx*3.7/this.ratio,dz*3.5,high*1.5));
      this.positionMode='angle';
    }
    this.draw();
  }
  showParts(yes){
    if(this.unit.pair)return;
    this.unit.marks.visible=this.unit.components.visible=yes;this.gpu.shadowMap.needsUpdate=true;this.draw();
  }
  zoom(k){this.eye.zoom=T.MathUtils.clamp(this.eye.zoom*k,.3,45);this.eye.updateProjectionMatrix();this.draw();}
}
