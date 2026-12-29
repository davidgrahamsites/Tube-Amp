// Assemble two KiCad board scenes about their cabinet datums. Millimeters.
import {T} from './renderer.js';
import {model} from './board.js';
const rad=Math.PI/180;
export function packet(direct,panel){
  const parts={...direct.design.parts,...panel.design.parts};
  if(Object.keys(parts).length!==144)throw Error('Unexpected control board identity');
  const d={pair:true,name:'Panel and Main',sub:'P1 · Direct connection',limits:[0,0,398,245],parts};
  return {design:d,direct,panel};
}
export async function assembled(input,limit){
  const [main,panel]=await Promise.all([model(input.direct,limit),model(input.panel,limit)]);
  const deck=new T.Group();
  const top=new T.Group(),lower=new T.Group();
  const m=input.direct.design.frame;
  const {floorX,pivotZ,pivotY,lift,mainY,topZ,panelX,panelY,panelZ,tilt}=m;
  // The review camera faces Main. Its local X increases to cabinet left.
  const primary=new T.Group(),strip=new T.Group();
  primary.add(main.deck);strip.add(panel.deck);
  primary.position.set(0,topZ-main.z0,-mainY-main.d.thickness);
  primary.rotation.x=Math.PI/2;
  lower.position.set(0,pivotZ+lift,-pivotY);
  primary.position.sub(new T.Vector3(0,pivotZ,-pivotY));
  lower.rotation.x=tilt*rad;
  lower.add(primary);
  strip.position.set(floorX-panelX-panel.x0-main.x0,panelZ,-panelY-panel.z0);
  strip.rotation.y=Math.PI;
  top.add(strip);
  deck.add(lower,top);
  deck.position.set(0,-269,137);
  deck.updateMatrixWorld(true);
  const a=main.d.parts.J1090,b=panel.d.parts.J901;
  const center=(unit,x,y,h)=>unit.deck.localToWorld(new T.Vector3(x-unit.d.limits[0],h,y-unit.d.limits[1]));
  for(const [pin,net,x,y]of a.nets){
    const [,match,u,v]=b.nets.find(q=>q[0]===pin)||[];
    const bp=center(panel,u,v,0),mp=center(main,x,y,.8);
    if(match!==net||Math.abs(mp.x-bp.x)>.0001||Math.abs(mp.z-bp.z)>2.65)throw Error('Card contact alignment failed at '+pin);
  }
  const socket=center(panel,...b.xy,-9);
  // Test actual exported socket bounds as well as the pad centers.
  const physical=new T.Box3().setFromObject(panel.members.get('J901'),true);
  const mid=physical.getCenter(new T.Vector3());
  const bladeTip=center(main,...[a.xy[0],main.d.limits[1],.8]);
  const overlap=bladeTip.y-physical.min.y;
  if(Math.abs(mid.x-bladeTip.x)>.02||Math.abs(mid.z-bladeTip.z)>.06||Math.abs(overlap-7.6)>.08)
    throw Error('3D fit mismatch '+[mid.x-bladeTip.x,mid.z-bladeTip.z,overlap].map(n=>n.toFixed(3)).join(' / '));
  const changes=height=>{
    top.position.y=height;
    deck.updateMatrixWorld(true);
  };
  return {deck,pair:true,main,panel,socket,changes,components:{visible:true},marks:{visible:true},d:input.design,w:398,h:268};
}
