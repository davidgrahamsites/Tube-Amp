// The two labels identify the photographed rows. The cabinet outline is a separate study.
import {T} from './renderer.js';
export function rowLabels(group,item){
 for(const [i,names] of item.terminals.entries()){
  const paper=document.createElement('canvas');paper.width=1080;paper.height=728;
  const ctx=paper.getContext('2d');ctx.fillStyle='#18475a';ctx.fillRect(0,0,paper.width,paper.height);
  ctx.textAlign='center';ctx.fillStyle='#f0f7f4';ctx.font='bold 118px Helvetica,Arial,sans-serif';
  ctx.fillText('MATR0206',540,182);
  ctx.fillStyle='#9ce9ee';ctx.font='bold 66px Menlo,monospace';
  ctx.fillText('EI76 × 35   /   STUDY',540,290);
  ctx.fillRect(64,340,952,6);
  ctx.fillStyle='#f6f5f2';ctx.font='bold 55px Menlo,monospace';
  ctx.fillText(i?'THREE TABS':'FIVE TABS',540,463);
  const pitch=(i?item.assumed.secondary_pitch_mm:item.assumed.primary_pitch_mm)*1080/30;
  names.forEach((name,t)=>{
    const pos=540+(t-(names.length-1)*.5)*pitch;
    ctx.fillStyle='#ffffff';ctx.font='bold 72px Menlo,monospace';
    ctx.fillText(i&&name!=='0'?name+'Ω':name,pos,613);
    ctx.fillStyle='#ffad5a';ctx.fillRect(pos-6,656,12,72);
  });
  const ink=new T.CanvasTexture(paper);ink.colorSpace=T.SRGBColorSpace;ink.anisotropy=8;
  const panel=new T.Mesh(new T.PlaneGeometry(30,20.22),new T.MeshBasicMaterial({map:ink}));
  panel.rotation.order='ZXY';panel.rotation.x=Math.PI/2;panel.rotation.z=i*Math.PI;
  panel.position.set(0,i?28.51:-28.51,32);
  group.add(panel);
 }
}
export function spaceEdges(frame){
 const [w,d,h]=frame.nominal;
 const cube=new T.BoxGeometry(w,d,h);
 const edges=new T.EdgesGeometry(cube);cube.dispose();
 const lines=new T.LineSegments(edges,new T.LineBasicMaterial({color:0xd24a16,depthTest:false,transparent:true,opacity:.90}));
 lines.position.z=h/2;lines.visible=false;lines.renderOrder=20;
 return lines;
}
