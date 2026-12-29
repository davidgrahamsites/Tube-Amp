/* Recompute two branches in SI units. The UI has no hardware connection. */
(()=>{
 'use strict';
 const D=window.canModels, $=id=>document.getElementById(id);
 const cases=$('layout'),mode=$('leak'),series=$('series'),lead=$('lead'),air=$('air'),share=$('share');
 const titles={old:'B1',plug:'Plug clearance',spread:'Wider copper',clearance:'Power review'};
 const line=q=>q.line_V+' V '+(q.signal==='102'?'reference':'Drive');
 for(let i=D.trial.length-1;i>=0;i--){
   const q=D.trial[i];
   const label=[titles[q.layout],line(q),q.mode==='target'?'target':'restricted',q.mm+' mm'].join(' · ');
   cases.add(new Option(label,i));
 }
 cases.value=D.active;
 D.esr.forEach(r=>series.add(new Option(r.toFixed(2)+' Ω',r)));
 D.lead.forEach(r=>lead.add(new Option(r+' K/W',r)));
 series.selectedIndex=2;lead.selectedIndex=2;
 const fmt=(v,n)=>v.toFixed(n);
 function solution(q,esr,span,f,s,scheme){
   const g=D.G*f,a=q.theta[0][0]+span,b=q.theta[0][1],c=q.theta[1][0],d=q.theta[1][1]+span;
   const amps=[s*q.current_A,(1-s)*q.current_A],leak=scheme==='rated_test_current'?[q.test_W,q.test_W]:q.leakage_W;
   const ripple=amps.map(v=>esr*v*v);
   const heat=ripple.map((v,i)=>v+leak[i]);
   const det=(1+g*a)*(1+g*d)-g*g*b*c;
   function solve(u,v){return [((1+g*d)*u-g*b*v)/det,((1+g*a)*v-g*c*u)/det]}
   const [u,v]=q.empty_K;
   const r=solve(u+a*heat[0]+b*heat[1],v+c*heat[0]+d*heat[1]);
   const slope=solve(a+b,c+d);
   return r.map((x,i)=>{
     const qair=g*x, board=heat[i]-qair;
     return {temp:x+q.air_C,pad:q.air_C+x-span*board,amps:amps[i],ripple:ripple[i],
        leak:leak[i],watts:heat[i],qair,board,limit:(leak[i]+(D.limit-q.air_C-x)/slope[i])/q.mean_V}
   });
 }
 function update(){
   const q=D.trial[+cases.value],fraction=+air.value/100,part=+share.value;
   const rows=solution(q,+series.value,+lead.value,fraction,part,mode.value);
   $('fraction').textContent=air.value+'% · '+fmt(D.G*fraction*1000,2)+' mW/K';
   $('basis').textContent='Local air '+q.air_C+' °C · bank current '+fmt(q.current_A*1000,1)+' mA RMS · '+fmt(q.mean_V,2)+' V mean';
   rows.forEach((r,i)=>{
    const box=$('can'+i);
    const put=(key,val)=>{box.querySelector('[data-value="'+key+'"]').textContent=val};
    put('temp',fmt(r.temp,2)+' °C');put('pad',fmt(r.pad,2)+' °C');
    put('amps',fmt(r.amps*1000,1)+' mA');put('air',fmt(r.qair*1000,1)+' mW');
    put('loss',fmt(r.watts*1000,1)+' mW');put('leak',fmt(r.leak*1000,1)+' mW');
    put('ripple',fmt(r.ripple*1000,1)+' mW');
    put('leads',fmt(Math.abs(r.board)*1000,1)+' mW');put('toward',r.board>=0?'To pads ↓':'From pads ↑');
    box.classList.toggle('over',r.temp>=D.limit);
    box.style.setProperty('--load',Math.max(0,Math.min(100,100*(r.temp-70)/75))+'%');
   });
   const hot=Math.max(...rows.map(r=>r.temp)),lim=Math.min(...rows.map(r=>r.limit));
   $('outcome').textContent=(hot>=D.limit?'At or above 105 °C. ':'Both surfaces below 105 °C. ')+
     (lim>0?'Equal leakage reaches 105 °C at '+fmt(lim*1e6,1)+' µA per can.':'Ripple and board heat reach 105 °C even at zero leakage.');
   $('source').href='evidence/'+q.file;
   $('source').textContent=line(q)+' · pad calculation';
 }
 for(const x of [cases,air,share,series,lead,mode])x.addEventListener('input',update);
 $('reset').addEventListener('click',()=>{
    cases.value=D.active;mode.selectedIndex=0;series.selectedIndex=2;lead.selectedIndex=2;air.value=50;share.value='0.4';update()
 });
 update();
 window.canStudy=Object.freeze({solution});
})();
