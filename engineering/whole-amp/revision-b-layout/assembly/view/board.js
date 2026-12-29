// Adapt KiCad GLB components, board cutouts and vector plots to one millimeter scene.
import {T,GLTFLoader,gunzipSync} from './renderer.js';
import {markings} from './printing.js';
const zipBytes = encoded => gunzipSync(Uint8Array.from(atob(encoded),s=>s.charCodeAt(0)));
const text = encoded => new TextDecoder().decode(zipBytes(encoded));
const PI = Math.PI;
function edgeOutline(d){
  const [l,t,r,b]=d.limits, curves=[],lines=d.outline.filter(e=>e[0]===0).map(e=>e.slice(1));
  const same=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1])<.005;
  const first=lines.find(a=>a.some(p=>Math.abs(p[1]-t)<.06)&&a.some(p=>Math.abs(p[0]-l)<5))||lines[0];
  const pts=[...first]; lines.splice(lines.indexOf(first),1);
  while(lines.length&&pts.length<80&&!same(pts[0],pts.at(-1))){
    let i=lines.findIndex(e=>e.some(p=>same(p,pts.at(-1))));
    if(i<0) break;
    const pair=lines.splice(i,1)[0];pts.push(same(pair[0],pts.at(-1))?pair[1]:pair[0]);
  }
  if(!same(pts[0],pts.at(-1))) throw Error("Open board outline");
  const shape=new T.Shape(pts.map(([x,y])=>new T.Vector2(x-l,t-y)));
  function hole(x,y,w,h,a=0,plate=false){
    if(!(w>0&&h>0)) return;
    const R=Math.min(w,h)/2, L=Math.abs(h-w), cx=x-l,cy=t-y;
    const ang=PI*a/180+(w<h?PI/2:0);
    const c=Math.cos(ang),s=Math.sin(ang), path=new T.Path();
    if(L<.001)path.absarc(cx,cy,R,0,2*PI,false);
    else{
      path.absarc(cx+c*L/2,cy+s*L/2,R,ang-PI/2,ang+PI/2,false);
      path.absarc(cx-c*L/2,cy-s*L/2,R,ang+PI/2,ang+1.5*PI,false);
      path.closePath();
    }
    shape.holes.push(path);
    if(plate&&L<.001)curves.push([cx,cy,R]);
  }
  for(const [kind,p,q] of d.outline)if(kind===3){
    const v=2*Math.hypot(p[0]-q[0],p[1]-q[1]);hole(...p,v,v);
  }
  const cuts=d.outline.filter(e=>e[0]===2);
  while(cuts.length){
    const [,p,q]=cuts.shift(),dia=Math.hypot(p[0]-q[0],p[1]-q[1]);
    const i=cuts.findIndex(([,u,v])=>Math.abs((u[1]+v[1])-(p[1]+q[1]))<.01);
    if(i<0)throw Error("Slot radius lacks a matching end");
    const [,u,v]=cuts.splice(i,1)[0];
    hole((p[0]+u[0])/2,(p[1]+q[1])/2,Math.abs(u[0]-p[0])+dia,dia);
  }
  for(const h of d.holes)hole(...h);
  return {shape,curves};
}
async function plot(d,layers,side,width,height){
  const cvs=document.createElement('canvas');
  cvs.width=width;cvs.height=height;
  const ctx=cvs.getContext('2d',{alpha:false});
  ctx.fillStyle='#092640';ctx.fillRect(0,0,width,height);
  for(const [layer,ink] of [['Cu','#10476b'],['Mask','#edc280'],['Silkscreen','#f1f5f0']]){
    const raw=layers[side+'.'+layer];
    const svg=text(raw).replaceAll('#000000',ink).replaceAll('#FFFFFF','#102132')
      .replace(/width="[^"]+mm" height="[^"]+mm"/,'width="'+width+'" height="'+height+'" preserveAspectRatio="none"');
    const url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));
    try{
      const img=new Image();img.src=url;await img.decode();
      ctx.drawImage(img,0,0,width,height);
    }finally{ URL.revokeObjectURL(url); }
  }
  const [l,t,r,b]=d.limits;
  ctx.fillStyle='#082238';
  for(const [x,y,v]of d.vias){
    ctx.beginPath();ctx.arc((x-l)*width/(r-l),(y-t)*height/(b-t),.57*v*width/(r-l),0,PI*2);ctx.fill();
  }
  const texture=new T.CanvasTexture(cvs);
  texture.colorSpace=T.SRGBColorSpace;texture.anisotropy=8;
  return new T.MeshStandardMaterial({map:texture,roughness:.51,metalness:.19,side:T.DoubleSide});
}
function face(shape,w,h,material,z){
  const geo=new T.ShapeGeometry(shape,8);
  const {position,uv}=geo.attributes;
  for(let i=0;i<position.count;i++)uv.setXY(i,position.getX(i)/w,1+position.getY(i)/h);
  const mesh=new T.Mesh(geo,material);mesh.position.z=z;mesh.receiveShadow=true;
  return mesh;
}
async function substrate(d,layers,maxSize){
  const [l,t,r,b]=d.limits,w=r-l,h=b-t;
  const {shape,curves}=edgeOutline(d);
  const dim=Math.min(maxSize,6144);
  const px=Math.min(dim/w,dim/h,26),v=Math.ceil(px*w),u=Math.ceil(px*h);
  const [top,back]=await Promise.all(['F','B'].map(s=>plot(d,layers,s,v,u)));
  const sheet=new T.Group();
  const edges=new T.ExtrudeGeometry(shape,{depth:d.thickness,bevelEnabled:false,curveSegments:8});
  const edgeMat=new T.MeshStandardMaterial({color:0x967453,roughness:.74});
  const side=new T.Mesh(edges,edgeMat);
  side.castShadow=true;side.receiveShadow=true;
  sheet.add(side,face(shape,w,h,top,d.thickness+.009),face(shape,w,h,back,-.009));
  const barrel=new T.CylinderGeometry(1,1,1,16,1,true);
  barrel.rotateX(PI/2);
  const pins=new T.InstancedMesh(barrel,new T.MeshStandardMaterial({color:0xb67f47,roughness:.44,metalness:.55,side:T.DoubleSide}),curves.length);
  curves.forEach(([x,y,r],i)=>pins.setMatrixAt(i,new T.Matrix4().makeScale(r*.965,r*.965,d.thickness).setPosition(x,y,d.thickness*.5)));
  sheet.add(pins);sheet.rotation.x=-PI/2;
  return sheet;
}
export async function model(packet,maxSize){
  const {design:d,layers}=packet,[l,t,r,b]=d.limits;
  const [base,gltf]=await Promise.all([substrate(d,layers,maxSize),new GLTFLoader().parseAsync(zipBytes(packet.glb).buffer,'')]);
  const deck=new T.Group(),components=gltf.scene;
  const members=new Map();
  components.scale.setScalar(1000);
  components.position.set(-l,0,-t);
  components.traverse(node=>{
    if(d.parts[node.name]){
      // KiCad's GLB origins use the copper stack. Seat the solids on the 1.60 mm review faces.
      const ref=node.name,p=d.parts[ref],top=p.rear?0:d.thickness;
      const base=node.position.y*1000;
      if(Math.abs(base-top)>.16)throw Error('Unexpected mount datum at '+ref);
      node.position.y=top/1000;
      members.set(ref,node);node.userData.ref=ref;
    }
    if(!node.isMesh)return;
    node.castShadow=node.receiveShadow=true;
    const mat=node.material;
    if(mat){
      const c=mat.color;
      const metal=c.r>.24&&Math.max(c.r,c.g,c.b)-Math.min(c.r,c.g,c.b)<.14&&c.r<.72;
      mat.metalness=metal?.55:.045;
      mat.roughness=metal?.33:.47;
      if(c.r>.82&&c.g>.82&&c.b>.82)c.multiplyScalar(.74);
      if(c.g>c.r*1.95&&c.g>1.6*c.b)c.set('#138782');
    }
  });
  deck.add(base,components);deck.position.set(-(r-l)*.5,0,-(b-t)*.5);
  deck.updateMatrixWorld(true);
  for(const [ref,p] of Object.entries(d.parts)){
    if(p.kind!=='land'&&!members.has(ref)) throw Error('Lost '+ref);
  }
  const marks=markings(deck,d.parts,members);
  return {deck,base,components,marks,members,d,w:r-l,h:b-t,x0:(l+r)/2,z0:(t+b)/2};
}
export function dispose(group){
  const geos=new Set(),mats=new Set();
  group.traverse(o=>{if(o.isMesh){geos.add(o.geometry);mats.add(o.material);if(o.isInstancedMesh)o.dispose();}});
  for(const g of geos)g.dispose();
  for(const m of mats){if(m.map)m.map.dispose();m.dispose();}
}
