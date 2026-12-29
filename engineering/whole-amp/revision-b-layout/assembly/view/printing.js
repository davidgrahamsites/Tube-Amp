// Use the assigned design values on flat case tops. These marks are illustrations.
import {T} from './renderer.js';
const inks={
 film:'#f9eade',poly:'#d6e7ec',tdk:'#eeeae2',pet:'#172834',wima:'#fdf7ea',
 link:'#e8edf2',block:'#263144',socket:'#d0d2ca',relay:'#162835',coil:'#f7efde'
};
function printFace(style,p,ratio){
  const cv=document.createElement('canvas');
  const w=cv.width=640,h=cv.height=Math.round(w/ratio);
  const ctx=cv.getContext('2d');
  const value=p.value.replace(/(\d)u/g,'$1µ').replace(/(\d)(µ|n|p)(?= |$)/g,'$1 $2F');
  const rows=style==='socket'?[p.mpn]:style==='relay'?[p.mpn.split(' ')[0],p.mpn.split(' ').slice(1).join(' ')].filter(Boolean):
     style==='link'?[p.mpn,value]:style==='block'?[value]:[value,p.mpn].filter((s,i)=>s&&s.length<=17&&(i===0||ratio<3&&s!==value));
  const color=inks[style];
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;
  let y=rows.length>1?h*.335:h*.53;
  rows.forEach((line,i)=>{
    let size=Math.min(120,h*(i===0?(rows.length>1?.46:.69):.28));
    ctx.font='bold '+size+'px "Helvetica Neue", Arial, sans-serif';
    size*=Math.min(1,.93*w/(ctx.measureText(line).width||1));
    ctx.font='bold '+size+'px "Helvetica Neue", Arial, sans-serif';
    ctx.fillText(line,w*.5,y);
    y=h*.752;
  });
  const t=new T.CanvasTexture(cv);
  t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t;
}
export function markings(unit,parts,members){
  const marks=new T.Group();
  for(const [ref,node] of members.entries()){
    const p=parts[ref];
    if(p.rear||!inks[p.style])continue;
    const b=new T.Box3().setFromObject(node);
    const size=b.getSize(new T.Vector3());
    const pos=unit.worldToLocal(b.getCenter(new T.Vector3()));
    const side=size.z>size.x;
    const long=Math.max(size.x,size.z)*(p.style==='socket'?.59:.82);
    const short=Math.min(size.x,size.z)*(p.style==='socket'?.43:.72);
    const texture=printFace(p.style,p,long/short);
    const mat=new T.MeshStandardMaterial({transparent:true,map:texture,depthWrite:false,roughness:.8,opacity:.92});
    const ink=new T.Mesh(new T.PlaneGeometry(long,short),mat);
    ink.rotation.x=-Math.PI/2;
    if(side)ink.rotateZ(Math.PI/2);
    ink.position.set(pos.x,b.max.y+.023,pos.z);
    ink.userData.ref=ref;ink.renderOrder=2;
    marks.add(ink);
  }
  unit.add(marks);
  return marks;
}
