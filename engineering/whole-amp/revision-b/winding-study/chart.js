/* View stored models only. The reader has no equipment interface or setting output. */
(() => {
  'use strict';
  const D=window.windingDisplay;
  const $=id=>document.getElementById(id),supply=$('supply'),branch=$('branch'),range=$('sample');
  const fmt=(n,d=3)=>(n*1000).toFixed(d);
  const plot=$('progress'),g=plot.getContext('2d');
  const div=(tag,value)=>{const el=document.createElement(tag);el.textContent=value;return el};
  const physical=(r,index)=>branch.value==='max'?Math.max(r.Rt[index],r.Ra[index],r.Rb[index]):r[branch.value][index];
  const mode=$('error');
  D.series.forEach((d,i)=>supply.add(new Option(d.volts+' V · '+d.hz+' Hz',i)));
  function axes(){
    const item=D.series[supply.selectedIndex],i=Number(range.value);
    const rect=plot.getBoundingClientRect(),w=Math.max(240,rect.width),h=286;
    plot.width=Math.round(w*2);plot.height=h*2;
    g.setTransform(2,0,0,2,0,0);
    const x=n=>35+n/800*(w-46),y=t=>h-32-(t-244)/39*(h-62);
    const path=(points,color,weight=1,dash=[])=>{
      g.beginPath();g.lineWidth=weight;g.strokeStyle=color;g.setLineDash(dash);
      points.forEach(([a,b],j)=>j?g.lineTo(a,b):g.moveTo(a,b));g.stroke();g.setLineDash([])
    };
    g.fillStyle='#101f39';g.fillRect(0,0,w,h);
    g.font='12px system-ui';g.textAlign='center';
    for(let start of [0,400]){
      g.fillStyle='#263b58';g.fillRect(x(start),y(283),x(100)-x(0),y(244)-y(283));
      g.fillStyle='#dce8ff';g.fillText(start?'2':'1',x(start+50),20);
    }
    g.fillStyle='#dce8ff';g.fillText('mA',17,19);
    for(let t of [245,250,255,260,265,270,275,280]){
      const red=t===275;
      path([[x(0),y(t)],[x(800),y(t)]],red?'#ff8292':'#385071',red?1.8:1,red?[7,4]:[]);
      g.fillStyle=red?'#ffabb6':'#ccdbf4';g.fillText(String(t),17,y(t)+4)
    }
    for(let j=0;j<=800;j+=w<550?200:100){
      g.textAlign=j===800?'right':'center';
      g.fillStyle='#ccdbf4';g.fillText(String(j+300),x(j),h-11)
    }
    const arr=item.arms,physicalTrace=arr.Rt.map((_,j)=>physical(arr,j)),indicated=arr[mode.value];
    for(const [trace,c] of [[physicalTrace,'#5fe0ed'],[indicated,'#ffd389']]){
      path(trace.map((v,j)=>[x(j),y(v)]),c,1.55);
      g.beginPath();g.fillStyle=c;g.arc(x(i),y(trace[i]),4,0,2*Math.PI);g.fill()
    }
    path([[x(i),y(283)],[x(i),y(244)]],'#feffff',1,[4,4]);
    const step=i<100?'First event':i<400?'Recovery 1':i<500?'Second event':'Recovery 2';
    $('time').textContent=(i+300)+' ms · '+step;
    $('wire').textContent=physicalTrace[i].toFixed(3)+' mA';
    $('sensor').textContent=indicated[i].toFixed(3)+' mA';
    range.setAttribute('aria-valuetext',$('time').textContent);
  }
  function change(){
    const r=D.series[supply.selectedIndex];
    $('source').href='evidence/'+r.file;
    $('source').textContent=r.volts+' V · '+r.steps+' steps per cycle';
    $('facts').textContent='All timings at +2% · first peak '+fmt(r.first)+' mA · second peak '+fmt(r.slow)+
       ' mA · fast peak '+fmt(r.fast)+' mA'+(r.earliest?' · first slow crossing '+fmt(r.earliest)+' ms':' · no slow crossing');
    const names=['First event','Recovery 1','Second event','Recovery 2','Both events and recovery'];
    $('loss').replaceChildren(...r.loss.map((row,i)=>{
      const tr=document.createElement('tr');
      tr.append(div('td',names[i]),...row.map((z,j)=>div('td',j===2||j===4?fmt(z,2):z.toFixed(4))));
      return tr
    }));
    axes()
  }
  plot.addEventListener('pointerdown',e=>{
    const b=plot.getBoundingClientRect();range.value=Math.round(800*(e.clientX-b.left-35)/(b.width-46));axes()
  });
  supply.addEventListener('change',change);mode.addEventListener('change',axes);branch.addEventListener('change',axes);
  range.addEventListener('input',axes);new ResizeObserver(axes).observe(plot);
  const shunt=$('shunt');
  const names={CB349:'2% comparison',existing:'WSK2512 · 75 K',cooler:'WSK2512 · 40 K',
   CSM2512:'CSM2512 · 75 K',foil_family:'CSM2512F family',gain_target:'1.80% trial',
   RESI_trim:'RESI · fitted',RESI_raw:'RESI · initial tolerance',RESI_solder:'RESI · initial and solder',design:'1.40% trial'};
  D.options.forEach(o=>shunt.add(new Option(names[o.key],o.key)));
  function compare(){
    const o=D.options[shunt.selectedIndex];
    $('budget').textContent=o.part+' · upper gain error '+(o.gain*100).toFixed(5)+'%';
    $('intervals').replaceChildren(...o.groups.map(row=>{
      const r=document.createElement('tr');
      r.append(div('td',row.volts+' V'),div('td',row.period+' ms'),div('td',row.steps));
      row.bounds.forEach(([lo,hi],j)=>{
        const limit=D.limits[j];
        const cell=div('td',fmt(lo)+'–'+fmt(hi));
        if(hi>=limit){
          const hit=lo>=limit;
          cell.className=hit?'hit':'cross';
          cell.append(div('span',hit?'Reaches':'Overlap'))
        }
        r.append(cell)
      });
      return r
    }))
  }
  shunt.value='RESI_trim';shunt.addEventListener('change',compare);
  change();compare()
})();
