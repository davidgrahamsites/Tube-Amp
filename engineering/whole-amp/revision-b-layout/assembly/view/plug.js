// Put one STEP housing at a time in the coordinate frame checked by poses.py.
import {T} from './renderer.js';
import {decode,body} from './studio.js';
import {dispose} from './board.js';
let request;
const V=(...a)=>new T.Vector3(...a);
function library(){
  if(window.RenegadeParts)return Promise.resolve(window.RenegadeParts);
  if(!request)request=new Promise((ok,fail)=>{
    const script=document.createElement('script');
    script.src='../evidence/hardware.js';
    script.onload=()=>{if(window.RenegadeParts)ok(window.RenegadeParts);else fail(new Error('Plug data unavailable.'))};
    script.onerror=()=>{request=null;fail(new Error('Cannot read the local plug library.'))};
    document.head.append(script);
  });
  return request;
}
export function mate(board,ref){
  const row=window.RenegadeMates?.[ref];
  if(row&&row.board===(board==='direct'?'main':board))return row;
}
export class PlugView{
  constructor(bench){this.bench=bench;this.epoch=0;}
  clear(){
    this.epoch++;
    const node=this.mesh;
    if(node){node.removeFromParent();dispose(node);this.bench.gpu.shadowMap.needsUpdate=true;}
    this.mesh=null;
    const canvas=this.bench.canvas;
    delete canvas.dataset.mate;delete canvas.dataset.pose;delete canvas.dataset.travel;delete canvas.dataset.difference;
  }
  async show(ref,row,lift){
    this.clear();
    const token=this.epoch,b=this.bench,unit=b.unit;
    const list=await library();
    if(token!==this.epoch)return false;
    const data=await decode(list[row.part].mesh);
    if(token!==this.epoch||unit!==b.unit)return false;
    const root=new T.Group();
    for(const item of data)root.add(body(item));
    const [x,y,z]=row.axes.map(a=>V(...a));
    const [left,top]=unit.d.limits;
    const zero=V(-left,unit.d.thickness,-top);
    root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(x,y,z));
    root.position.copy(zero).add(V(...row.origin));
    root.updateMatrixWorld(true);
    const bounds=new T.Box3().setFromObject(root,true);
    const actual=[...bounds.min.toArray(),...bounds.max.toArray()];
    const error=Math.max(...actual.map((q,i)=>Math.abs(q-zero.getComponent(i%3)-row.bounds[i])));
    if(error>.04){dispose(root);throw Error('Plug location check failed. Open the drawing.');}
    const amount=lift?row.pull:row.first,rise=lift?row.rise:0;
    root.position.addScaledVector(z,amount);root.position.y+=rise;root.userData.ref=ref;
    root.updateMatrixWorld(true);
    bounds.setFromObject(root,true);
    const goal=lift?row.lifted:row.visible;
    const delta=Math.max(...[...bounds.min.toArray(),...bounds.max.toArray()].map((q,i)=>Math.abs(q-zero.getComponent(i%3)-goal[i])));
    if(delta>.04){dispose(root);throw Error('Travel check failed. Open the drawing.');}
    b.canvas.dataset.travel=amount+','+rise;
    b.canvas.dataset.difference=delta.toFixed(5);
    unit.deck.add(root);this.mesh=root;
    const anchor=root.position.clone().add(unit.deck.position);
    const length=list[row.part].size[2];
    const mid=anchor.clone().addScaledVector(z,(length-amount)*.38);
    mid.y-=rise*.47;
    const width=Math.max(...list[row.part].size);
    let direction=V(.35,1,.89);
    if(row.part==='PH3')direction=V(.65,-1,.34);
    if(row.part==='PC2')direction=V(-.31,.89,1);
    if(/^(GM|MS)/.test(row.part))direction=y.clone().multiplyScalar(-1).addScaledVector(x,.26).addScaledVector(z,.82);
    if(['JC031','J1112'].includes(ref))direction=V(.35,1,-.81);
    const scale=Math.max(23,2.1*width,1.46*(length+amount)+8,rise+1.6*width);
    b.gpu.shadowMap.needsUpdate=true;
    b.frame(mid,direction,Math.max(scale,scale/b.ratio));
    b.canvas.dataset.mate=ref;
    b.canvas.dataset.pose=lift?'lifted':'trial';
    return true;
  }
}
