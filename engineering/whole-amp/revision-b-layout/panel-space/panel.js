'use strict'
{
 const $=id=>document.getElementById(id)
 const data=window.PANEL_DATA
 const path=points=>points.map(p=>p.join(',')).join(' ')
 const rect=([x,y,a,b],cls)=>'<rect class="'+cls+'" x="'+x+'" y="'+y+'" width="'+(a-x)+'" height="'+(b-y)+'"/>'
 const dot=(x,y,r,cls)=>'<circle class="'+cls+'" cx="'+x+'" cy="'+y+'" r="'+r+'"/>'
 const layer=($id,content)=>{$($id).innerHTML=content}
 const fix=n=>Number(n).toFixed(3)
 const fmt=x=>(Math.abs(x)<.0001?0:x).toFixed(3)
 const rowKey=row=>row.slice(0,5).join('/')
 const rows=new Map(data.rows.map(r=>[rowKey(r),r]))
 function update(){
  const [r,sign,x,y]=['radius','turn','offset','depth'].map(k=>Number($(k).value))
  const side=$('face').value,extra=$('extra').checked,chosen=Number($('roof').value)
  const item=rows.get([r,sign,x,y,side].join('/'))
  const screen=data.screens.find(g=>g.r===r&&g.sign===sign)
  const min=item[extra?10:9],margin=chosen-min,clear=item[5]
  const bad=clear<0||margin<0
  const study=data.offsets[side]
  let drawing='<polygon class="inside" points="'+path(data.inside)+'"/>'
  for(const sink of Object.values(data.sinks))drawing+=rect(sink,'sink')
  const hits=new Set(),pots=new Set()
  for(const [k,v] of Object.entries(study)){
   const [u,w,U,W]=v.rect.map((p,i)=>i%2?p+y:p+x)
   for(const [ref,t] of Object.entries(screen.boxes)){
    const [a,b,c,d]=t.rect
    if(u<=c&&U>=a&&w<=d&&W>=b){
     if(t.top+(extra?17.5:11.5)+4>chosen){hits.add(ref);pots.add(k)}
    }
   }
  }
  drawing+=rect([x,y,x+307,y+53],'frame')
  for(const [k,o] of Object.entries(data.docks)){
   const t=screen.boxes[k]
   if($('bounds').checked)drawing+=rect(t.rect,'bound')
   drawing+=rect(o.shape,hits.has(k)?'clash':o.kind)
  }
  for(const [ref,pts] of Object.entries(screen.lines)){
   drawing+='<polyline class="'+(clear<0?'badwire':'wire')+'" points="'+path(pts)+'"/>'
  }
  for(const [k,v]of Object.entries(study)){
   const cx=v.x+x,cy=v.y+y
   const cls=pots.has(k)?'warnpot':'pot'
   if($('bounds').checked)drawing+=rect(v.rect.map((p,i)=>i%2?p+y:p+x),'zone')
   drawing+=dot(cx,cy,12,cls)+dot(cx,cy,1.4,'shaft')
   drawing+='<text x="'+cx+'" y="'+(cy-4)+'" class="mark">'+k+'</text>'
  }
  layer('tray',drawing)
  $('depthText').textContent=y+' mm'
  $('roofText').textContent=chosen+' mm'
  $('minimum').textContent=fix(min)+' mm'
  $('gap').textContent=fmt(margin)+' mm'
  $('wall').textContent=fmt(clear)+' mm'
  $('indicator').dataset.state=bad?'fail':'clear'
  $('status').textContent=clear<0?'Front wall interference':margin<0?'More height required':'Within these trial limits'
  $('note').textContent=clear<0?'The front turn crosses the wall. Turn the wires toward the rear or reduce the trial radius.':(margin<0?
    (hits.size?'The projected control space crosses '+[...hits].sort().join(', ')+'.':'The connectors and first turns exceed the space under the lid.') :
    'Check wire routing and service access on the assembled unit.')
  $('limit').textContent=item[7]?'Highest overlapping pair at this setting is '+item[7]+' and '+item[8]+'.':'No projected overlap with a control.'
  const h=screen.boxes.J1011.top,z=64.4
  const levels=[['Main surface',z,'mainLevel'],['Plug top',z+17.89,'headLevel'],['End of straight lead',z+17.89+12.7,'straightLevel'],['Wire top',h,'bendLevel'],['Under lid',chosen-2,'lidLevel'],['Under control',chosen-2-(extra?17.5:11.5),'potLevel']]
  $('numbers').innerHTML=levels.map(([a,n,c])=>'<div><span>'+a+'</span><b>'+fix(n)+' mm</b></div>').join('')
 }
 for(const id of ['radius','turn','offset','depth','face','roof','extra','bounds'])$(id).addEventListener('input',update)
 $('default').addEventListener('click',()=>{$('spaces').reset();update()})
 update()
}
