// Render only the selected STEP mesh. Keep the CAD geometry in millimeters.
import {T,toCreasedNormals,OrbitControls,RoomEnvironment} from './renderer.js';
import {rowLabels,spaceEdges} from './transformer.js';
const V=(...a)=>new T.Vector3(...a);
const views={rear:[0,.0001,-1],angle:[.67,.53,1.11],base:[.15,-1,.25],plan:[0,1,.0001],elevation:[0,.0001,1]};
const metals=new Set(['tin','steel','brass','strap','alloy','saddle','anodized','aluminum','copper','getter']);
const tube=new Set(['glass','plate','valve collar','valve base','mica','support','electrode','getter','flash']);
export async function decode(str){
 const stream=new Blob([Uint8Array.from(atob(str),c=>c.charCodeAt(0))]).stream();
 return new Response(stream.pipeThrough(new DecompressionStream('deflate'))).json();
}
export function body(row){
 const [hex,role,finish,xyz,faces]=row;
 let geo=new T.BufferGeometry();
 geo.setAttribute('position',new T.Float32BufferAttribute(xyz,3));
 geo.setIndex(faces);
 if(finish==='tin' && xyz.length>20000)geo.computeVertexNormals();
 else {const seed=geo;geo=toCreasedNormals(seed,Math.PI/4);seed.dispose();}
 const surface=finish==='glass';
 const material=new T.MeshStandardMaterial({color:new T.Color('#'+hex),metalness:metals.has(finish)?.66:surface?.17:.11,roughness:surface?.21:metals.has(finish)?.385:.49,
   transparent:surface,depthWrite:!surface,envMapIntensity:surface?.96:.69,opacity:surface?.245:1,side:surface?T.FrontSide:T.DoubleSide});
 const o=new T.Mesh(geo,material);o.castShadow=!surface;o.receiveShadow=true;o.userData={role,finish};
 return o;
}
function mark(s){
 const large=s.key==='KCH',tank=s.key==='TANK';
 let width=s.nominal[0]*.76,depth=large?8.3:s.nominal[1]*.322;
 if(tank){width=31.5;depth=10.5;}
 const canvas=document.createElement('canvas');canvas.width=1024;canvas.height=Math.round(1024*depth/width);
 const ct=canvas.getContext('2d');ct.fillStyle=large?'#ecebe4':'#1a2431';ct.fillRect(0,0,canvas.width,canvas.height);
 ct.textAlign='left';ct.fillStyle=large?'#141f2e':'#fbf8ec';
 ct.font='bold '+Math.floor(Math.min(104,canvas.height*.34))+'px Helvetica,Arial,sans-serif';
 ct.fillText(s.name.toUpperCase(),34,large?canvas.height*.64:canvas.height*.48,944);
 if(!large){
   ct.fillStyle='#79dddf';ct.fillRect(36,canvas.height*.58,940,5);
   ct.font='bold '+Math.floor(Math.min(47,canvas.height*.148))+'px Menlo,monospace';
   ct.fillStyle='#bfcfdb';ct.fillText(s.key+'   /   '+s.role.toUpperCase(),36,canvas.height*.84,943);
 }
 const tex=new T.CanvasTexture(canvas);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8;
 const o=new T.Mesh(new T.PlaneGeometry(width,depth),new T.MeshBasicMaterial({map:tex}));
 o.position.z=s.bounds[5]+.025;if(tank)o.position.y=5;return o;
}
function release(node){
 if(!node)return;
 node.traverse(o=>{o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose()});
}
export class Studio{
 constructor(canvas){
  this.canvas=canvas;
  const renderer=this.renderer=new T.WebGLRenderer({antialias:true,alpha:true,canvas,preserveDrawingBuffer:true});
  renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  const room=new RoomEnvironment(),scene=this.scene=new T.Scene();
  const pm=new T.PMREMGenerator(renderer);
  scene.environment=pm.fromScene(room,.03).texture;room.dispose();pm.dispose();
  const camera=this.camera=new T.OrthographicCamera(-120,120,120,-120,.5,1500);
  const ctrl=this.ctrl=new OrbitControls(camera,canvas);
  ctrl.enableDamping=false;ctrl.enablePan=true;ctrl.screenSpacePanning=true;
  ctrl.zoomToCursor=true;ctrl.minZoom=.35;ctrl.maxZoom=15;
  const sun=this.sun=new T.DirectionalLight(0xfff6e8,2.55);
  sun.position.set(-38,246,42);sun.castShadow=true;
  sun.shadow.mapSize.set(1536,1536);Object.assign(sun.shadow.camera,{near:40,far:550,left:-131,right:131,top:131,bottom:-131});
  sun.shadow.normalBias=.066;sun.shadow.bias=-.000055;sun.shadow.radius=3;
  const fill=new T.DirectionalLight(0xc1ddff,1.04);fill.position.set(20,44,-82);
  const bounce=new T.DirectionalLight(0xffebd1,.7);bounce.position.set(130,-150,60);
  scene.add(sun,fill,bounce,new T.HemisphereLight(0xfffbf8,0xcfdafa,.78));
  this.shadow=new T.Mesh(new T.PlaneGeometry(700,650),new T.ShadowMaterial({transparent:true,opacity:.13,depthWrite:false,color:0x263346}));
  this.shadow.receiveShadow=true;this.shadow.rotation.x=-Math.PI/2;scene.add(this.shadow);
  ctrl.addEventListener('change',()=>this.draw());
  this.observer=new ResizeObserver(()=>this.resize());this.observer.observe(canvas);
  this.resize();
 }
 draw(){
  if(!this.root)return;
  this.shadow.visible=this.camera.position.y>this.ctrl.target.y+5;
  this.renderer.render(this.scene,this.camera);
 }
 resize(){
  const w=this.canvas.clientWidth,h=this.canvas.clientHeight;
  if(!w||!h)return;
  this.renderer.setSize(w,h,false);this.aspect=w/h;
  if(this.root)this.fit();
 }
 fit(){
  const cam=this.camera;
  cam.updateMatrixWorld(true);this.root.updateMatrixWorld(true);
  let ax=0,ay=0;
  this.root.traverse(obj=>{
   if(!obj.isMesh||!obj.visible)return;
   const m=new T.Matrix4().multiplyMatrices(cam.matrixWorldInverse,obj.matrixWorld);
   const b=obj.geometry.attributes.position;
   const t=V();
   for(let i=0;i<b.count;i++){
    t.fromBufferAttribute(b,i).applyMatrix4(m);
    ax=Math.max(ax,Math.abs(t.x));ay=Math.max(ay,Math.abs(t.y));
   }
  });
  const hy=Math.max(ay,ax/this.aspect)*1.19;
  Object.assign(cam,{top:hy,bottom:-hy,left:-hy*this.aspect,right:hy*this.aspect,zoom:1});
  cam.updateProjectionMatrix();this.draw();
 }
 preset(key='angle'){
  this.view=key;this.canvas.dataset.view=key;
  this.ctrl.target.set(0,0,0);
  this.camera.position.copy(V(...views[key]).normalize().multiplyScalar(344));
  this.ctrl.update();this.fit();
 }
 zoom(factor){const c=this.camera;c.zoom=T.MathUtils.clamp(c.zoom*factor,.35,15);c.updateProjectionMatrix();this.draw();}
 position(){
  this.root.position.set(0,0,0);
  const {bounds}=this.spec;
  this.valve.position.z=this.lift?(bounds[5]-bounds[2])*.22:0;
  this.root.updateMatrixWorld(true);
  const box=new T.Box3().setFromObject(this.root,true);
  this.root.position.copy(box.getCenter(V())).negate();
  this.shadow.position.y=this.root.position.y+box.min.y-.48;
  this.renderer.shadowMap.needsUpdate=true;
  this.preset(this.view||'angle');
 }
 referenceVisibility(visible){
  if(!this.reference)return;
  for(const o of this.reference)o.visible=visible;
  this.canvas.dataset.reference=visible?'shown':'hidden';
  this.renderer.shadowMap.needsUpdate=true;this.fit();
 }
 frameWire(on){
  if(!this.cage)return;
  this.cage.visible=on;this.canvas.dataset.frame=String(on);this.draw();
 }
 separate(state){this.lift=state;this.position();}
 async load(spec){
  const seq=this.id=Symbol();
  const [data,reference]=await Promise.all([decode(spec.mesh),spec.show_body?decode(window.RenegadeParts[spec.show_body].mesh):[]]);
  if(this.id!==seq)return false;
  if(this.root){this.scene.remove(this.root);release(this.root);}
  this.spec=spec;this.view='angle';this.lift=false;
  const root=this.root=new T.Group();this.valve=new T.Group();root.add(this.valve);
  root.rotation.x=-Math.PI/2;
  let triangleCount=0;
  for(const item of data){
   const o=body(item);triangleCount+=item[4].length/3;
   (tube.has(o.userData.role)?this.valve:root).add(o);
  }
  if(['ei','relay','tank','thm','irm','mgj','tesys'].includes(spec.style))root.add(mark(spec));
  this.cage=null;delete this.canvas.dataset.frame;
  this.reference=null;delete this.canvas.dataset.reference;
  if(reference.length){
   const parts=this.reference=reference.map(body);
   for(const o of parts)root.add(o);
   this.canvas.dataset.reference='shown';
  }
  if(spec.style==='open_ei'){
   rowLabels(root,spec);
   this.cage=spaceEdges(window.RenegadeParts[spec.frame]);root.add(this.cage);
   this.canvas.dataset.frame='false';
  }
  this.canvas.dataset.triangles=String(triangleCount);
  this.scene.add(root);this.position();return true;
 }
}

